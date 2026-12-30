"""Inventário de arquivos, metadados de mídia e hashes SHA-256."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from flask import current_app

from ..errors import AppError, NotFoundError, SecurityError, ValidationError
from ..models import CATEGORY_LABELS
from ..repositories import activity_repo, files_repo
from ..security import ensure_project_access_folder, resolve_under_root
from ..utils import iso_from_timestamp, now_iso
from .jobs import Cancelled
from .media import ffprobe_available, inspect_media_file
from .project_service import require_project

IGNORED_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".freebuff", ".idea", ".vscode"}
MEDIA_CATEGORIES = {"video", "audio", "image"}

EXTENSION_CATEGORIES = {
    "video": {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".mts", ".mpg", ".mpeg"},
    "audio": {".wav", ".mp3", ".flac", ".aac", ".ogg", ".m4a", ".opus", ".aiff"},
    "image": {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".svg"},
    "document": {".pdf", ".doc", ".docx", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".rtf"},
    "subtitle": {".srt", ".vtt", ".ass", ".ssa"},
    "script": {".fdx", ".fountain", ".txt", ".md", ".markdown"},
    "blender": {".blend", ".blend1"},
    "code": {".py", ".js", ".ts", ".sh", ".bat", ".ps1", ".json", ".html", ".css", ".yml", ".yaml"},
}


def category_for_extension(extension: str) -> str:
    ext = extension.lower()
    if not ext.startswith("."):
        ext = f".{ext}"
    for category, extensions in EXTENSION_CATEGORIES.items():
        if ext in extensions:
            return category
    return "other"


def sha256_file(path: str | Path, chunk_size: int | None = None, *, progress=None) -> str:
    """Calcula SHA-256 em blocos, sem carregar o arquivo inteiro na memória."""
    size = chunk_size or int(current_app.config.get("HASH_CHUNK_BYTES", 1024 * 1024))
    digest = hashlib.sha256()
    cancellation = getattr(progress, "cancelled", None)
    with open(path, "rb") as handle:
        before = os.fstat(handle.fileno())
        while True:
            if cancellation and cancellation.is_set():
                raise Cancelled()
            chunk = handle.read(size)
            if not chunk:
                break
            digest.update(chunk)
        after = Path(path).stat()
        if not os.path.samestat(before, after) or (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise OSError("O arquivo mudou durante a leitura.")
    return digest.hexdigest()


def _collect_entries(root: Path, progress=None) -> tuple[list[dict], dict]:
    max_files = int(current_app.config.get("SCAN_MAX_FILES", 20000))
    max_depth = int(current_app.config.get("SCAN_MAX_DEPTH", 16))
    items: list[dict] = []
    stats = {"skipped_links": 0, "skipped_ignored": 0, "skipped_depth": 0, "unreadable_dirs": 0}
    stack: list[tuple[Path, int]] = [(root, 0)]
    if progress:
        progress(0, 0, "Mapeando a pasta autorizada...")
    while stack:
        directory, depth = stack.pop()
        if progress:
            progress(0, 0, f"Mapeando pasta · {len(items)} arquivos encontrados")
        try:
            if directory.resolve(strict=True) != directory:
                raise ValidationError("A pasta mudou durante o inventário. Confira o projeto e tente novamente.")
            with os.scandir(directory) as iterator:
                entries = []
                for entry in iterator:
                    if len(entries) >= max(1024, max_files * 2):
                        raise ValidationError("Diretório muito extenso. Selecione uma subpasta.")
                    entries.append(entry)
                entries.sort(key=lambda entry: entry.name.lower())
        except OSError:
            stats["unreadable_dirs"] += 1
            continue
        for entry in entries:
            entry_path = Path(entry.path)
            try:
                is_link = entry.is_symlink()
                is_junction = hasattr(entry_path, "is_junction") and entry_path.is_junction()
            except OSError:
                stats["skipped_links"] += 1
                continue
            if is_link or is_junction:
                stats["skipped_links"] += 1
                continue
            if entry.name.startswith(".") or entry.name in IGNORED_DIRS:
                stats["skipped_ignored"] += 1
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if depth + 1 > max_depth:
                        stats["skipped_depth"] += 1
                        continue
                    stack.append((entry_path, depth + 1))
                    continue
                if not entry.is_file(follow_symlinks=False):
                    continue
                file_stat = entry.stat(follow_symlinks=False)
                if file_stat.st_nlink > 1:
                    stats["skipped_links"] += 1
                    continue
                resolved = entry_path.resolve(strict=True)
                resolved.relative_to(root)
            except (OSError, ValueError):
                stats["skipped_links"] += 1
                continue
            if len(items) >= max_files:
                raise ValidationError(
                    f"A pasta ultrapassa o limite de {max_files} arquivos. Escolha uma subpasta menor."
                )
            rel_path = resolved.relative_to(root).as_posix()
            extension = Path(entry.name).suffix.lower()
            items.append(
                {
                    "abs": resolved,
                    "rel_path": rel_path,
                    "name": entry.name,
                    "extension": extension,
                    "size_bytes": file_stat.st_size,
                    "mtime": file_stat.st_mtime,
                    "modified_at": iso_from_timestamp(file_stat.st_mtime),
                    "category": category_for_extension(extension),
                }
            )
    return items, stats


def _scan_metadata(item: dict, *, ffprobe_on: bool, checked_at: str) -> dict:
    meta = {
        "rel_path": item["rel_path"],
        "name": item["name"],
        "extension": item["extension"],
        "category": item["category"],
        "size_bytes": item["size_bytes"],
        "modified_at": item["modified_at"],
        "available": True,
        "media_checked_at": None,
    }
    if ffprobe_on and item["category"] in MEDIA_CATEGORIES:
        media = inspect_media_file(item["abs"])
        meta["media_checked_at"] = checked_at
        if media:
            meta.update(media)
    return meta


def scan_project(db, project_id: int, *, calculate_hashes: bool = False, progress=None) -> dict:
    """Analisa a pasta do projeto, sem alterar os arquivos originais.

    Atualiza o inventário: novos, modificados, ausentes e inalterados.
    Não remove registros antigos: arquivos ausentes ficam com available = 0.
    """
    project = require_project(db, project_id, allow_archived=False)
    root = Path(ensure_project_access_folder(project)).resolve()
    ffprobe_on = ffprobe_available()
    now = now_iso()
    items, stats = _collect_entries(root, progress)
    total = len(items)
    existing = {row["rel_path"]: row for row in files_repo.all_files_raw(db, project_id)}
    seen: set[str] = set()
    summary = {
        "scanned": total,
        "added": 0,
        "modified": 0,
        "unchanged": 0,
        "missing": 0,
        "skipped_links": stats["skipped_links"],
        "skipped_ignored": stats["skipped_ignored"],
        "skipped_depth": stats["skipped_depth"],
        "unreadable_dirs": stats["unreadable_dirs"],
        "hashes_calculated": 0,
        "hash_errors": 0,
        "ffprobe_available": ffprobe_on,
        "calculate_hashes": bool(calculate_hashes),
        "finished_at": now,
    }
    for index, item in enumerate(items, start=1):
        if progress:
            progress(index - 1, total, f"Analisando {item['rel_path']}")
        seen.add(item["rel_path"])
        old = existing.get(item["rel_path"])
        reuse = old and old["available"] and old.get("media_checked_at") and old["size_bytes"] == item["size_bytes"] and old["modified_at"] == item["modified_at"]
        if item["category"] in MEDIA_CATEGORIES and not reuse:
            item["abs"] = resolve_under_root(root, item["rel_path"])
        meta = _scan_metadata(item, ffprobe_on=ffprobe_on and not reuse, checked_at=now)
        if reuse:
            for field in ("duration_seconds","width","height","fps","video_codec","audio_codec","has_audio","media_checked_at"):
                meta[field] = old.get(field)
        changed = False
        if old is None:
            file_id = files_repo.insert_inventory_file(db, project_id, meta)
            summary["added"] += 1
            changed = True
        else:
            file_id = int(old["id"])
            changed = (
                int(old["size_bytes"]) != int(item["size_bytes"])
                or old["modified_at"] != item["modified_at"]
                or not bool(old["available"])
            )
            # Um arquivo que reapareceu com os mesmos metadados não é "modificado" se estava apenas ausente.
            content_changed = int(old["size_bytes"]) != int(item["size_bytes"]) or old["modified_at"] != item["modified_at"]
            files_repo.update_inventory_file(db, file_id, meta)
            if content_changed:
                summary["modified"] += 1
                changed = True
            else:
                summary["unchanged"] += 1
                changed = changed and not bool(old["available"])
        if calculate_hashes and (old is None or changed or not old.get("sha256")):
            try:
                target = resolve_under_root(root, item["rel_path"])
                digest = sha256_file(target, int(current_app.config.get("HASH_CHUNK_BYTES", 1024 * 1024)), progress=progress)
                stat_after = target.stat()
                files_repo.update_hash(db, file_id, digest, stat_after.st_size, stat_after.st_mtime, now_iso())
                summary["hashes_calculated"] += 1
            except (OSError, AppError):
                summary["hash_errors"] += 1
        if progress and (index % 5 == 0 or index == total):
            progress(index, total, f"Analisando {item['rel_path']}")
    for rel_path, old in existing.items():
        if rel_path in seen or stats["unreadable_dirs"] or stats["skipped_depth"]:
            continue
        summary["missing"] += 1
        if bool(old["available"]):
            files_repo.set_available(db, int(old["id"]), False)
    if progress:
        progress(total, total, "Gravando inventário...")
    message = (
        f"Inventário atualizado: {summary['added']} novo(s), {summary['modified']} modificado(s), "
        f"{summary['missing']} ausente(s), {summary['unchanged']} sem alteração."
    )
    activity_repo.log(db, project_id, "inventario", message, {"resumo": summary})
    if hasattr(progress, "commit_point"):
        progress.commit_point()
    db.commit()
    return summary


def hash_project_files(
    db,
    project_id: int,
    *,
    file_ids: list[int] | None = None,
    only_missing: bool = False,
    progress=None,
) -> dict:
    project = require_project(db, project_id, allow_archived=False)
    root = Path(ensure_project_access_folder(project)).resolve()
    all_rows = files_repo.all_files_raw(db, project_id)
    if only_missing:
        selected = [row for row in all_rows if bool(row["available"]) and not row.get("sha256")]
    elif file_ids is not None:
        wanted = set(file_ids)
        selected = [row for row in all_rows if int(row["id"]) in wanted]
        if len(selected) != len(wanted):
            raise ValidationError("Um ou mais arquivos selecionados não pertencem a este projeto.")
    else:
        selected = all_rows
    total = len(selected)
    summary = {"selected": total, "hashed": 0, "missing": 0, "errors": [], "finished_at": now_iso()}
    chunk = int(current_app.config.get("HASH_CHUNK_BYTES", 1024 * 1024))
    for index, row in enumerate(selected, start=1):
        rel_path = row["rel_path"]
        if progress:
            progress(index - 1, total, f"Calculando hash de {rel_path}")
        try:
            target = resolve_under_root(root, rel_path)
        except AppError as exc:
            summary["errors"].append(f"{rel_path}: {exc.message}")
            continue
        if not target.is_file():
            summary["missing"] += 1
            files_repo.set_available(db, int(row["id"]), False)
            continue
        try:
            digest = sha256_file(target, chunk, progress=progress)
            stat_after = target.stat()
            files_repo.update_hash(db, int(row["id"]), digest, stat_after.st_size, stat_after.st_mtime, now_iso())
            if not bool(row["available"]):
                files_repo.set_available(db, int(row["id"]), True)
            summary["hashed"] += 1
        except OSError as exc:
            summary["errors"].append(f"{rel_path}: {exc.strerror or 'falha de leitura'}")
        if progress and (index % 3 == 0 or index == total):
            progress(index, total, f"Hash registrado: {rel_path}")
    if progress:
        progress(total, total, "Gravando hashes...")
    activity_repo.log(
        db, project_id, "hash",
        f"Hashes SHA-256 registrados: {summary['hashed']} de {total} arquivo(s) selecionado(s).",
        {"hashed": summary["hashed"], "missing": summary["missing"]},
    )
    if hasattr(progress, "commit_point"):
        progress.commit_point()
    db.commit()
    return summary


def probe_project_file(db, project_id: int, file_id: int) -> dict:
    require_project(db, project_id, allow_archived=False)
    file = files_repo.get_file(db, project_id, file_id)
    if not file:
        raise NotFoundError("Arquivo não encontrado neste projeto.")
    project = require_project(db, project_id, allow_archived=False)
    root = Path(ensure_project_access_folder(project)).resolve()
    target = resolve_under_root(root, file["rel_path"])
    checked_at = now_iso()
    if not target.is_file():
        files_repo.set_available(db, file_id, False)
        db.commit()
        return {"file": files_repo.get_file(db, project_id, file_id), "inspecionado": False, "mensagem": "Arquivo ausente no disco."}
    files_repo.set_available(db, file_id, True)
    if file["category"] not in MEDIA_CATEGORIES:
        db.commit()
        return {"file": files_repo.get_file(db, project_id, file_id), "inspecionado": False, "mensagem": "Este tipo de arquivo não tem metadados de mídia para inspecionar."}
    if not ffprobe_available():
        db.commit()
        return {"file": files_repo.get_file(db, project_id, file_id), "inspecionado": False, "mensagem": "FFprobe indisponível. Os metadados de mídia não foram verificados."}
    media = inspect_media_file(target)
    files_repo.update_media(db, file_id, media, checked_at)
    db.commit()
    return {
        "file": files_repo.get_file(db, project_id, file_id),
        "inspecionado": media is not None,
        "mensagem": "Metadados atualizados com FFprobe." if media else "FFprobe não conseguiu interpretar este arquivo.",
    }


def inspect_file_against_hash(
    root: str | Path | None,
    rel_path: str,
    stored_sha256: str | None,
    *,
    size_bytes: int | None = None,
    mtime: float | None = None,
    cache: dict | None = None,
) -> dict:
    """Compara um arquivo atual com um hash registrado.

    Retorno: state em {'sem_pasta','caminho_invalido','ausente','sem_hash','integro','alterado'}.
    """
    if not root:
        return {"state": "sem_pasta", "sha256_atual": None}
    try:
        target = resolve_under_root(root, rel_path)
    except AppError:
        return {"state": "caminho_invalido", "sha256_atual": None}
    if not target.is_file():
        return {"state": "ausente", "sha256_atual": None}
    if not stored_sha256:
        return {"state": "sem_hash", "sha256_atual": None}
    # A comparação é sempre feita pelo conteúdo (SHA-256), não apenas por tamanho/data.
    # Assim, uma alteração que preserve tamanho e data de modificação também é detectada.
    try:
        if cache is not None and rel_path in cache:
            current = cache[rel_path]
        else:
            current = sha256_file(target)
            if cache is not None:
                cache[rel_path] = current
    except (OSError, AppError):
        return {"state": "ausente", "sha256_atual": None}
    return {"state": "integro" if current == stored_sha256 else "alterado", "sha256_atual": current}


def category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category, category)
