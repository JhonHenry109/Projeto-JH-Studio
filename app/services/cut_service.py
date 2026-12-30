"""Cortes locais com origem inventariada e publicação exclusiva de uma cópia MP4."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import subprocess
import time
from pathlib import Path
from uuid import uuid4

from ..database import get_db
from ..errors import AppError, ConflictError, NotFoundError, SecurityError, ValidationError
from ..models import validate_cut_payload
from ..repositories import activity_repo, files_repo, scenes_repo
from ..security import ensure_project_access_folder, resolve_under_root
from ..utils import iso_from_timestamp, now_iso
from . import media
from .inventory_service import category_for_extension
from .project_service import require_project

OUTPUT = "Cortes JH"
CHANGED = "O vídeo ou a pasta mudou. Atualize o inventário e abra o corte novamente."


def source(db, pid, sid, fid, expected=None):
    project = require_project(db, pid, allow_archived=False)
    scene = scenes_repo.get_scene(db, pid, sid)
    file = files_repo.get_file(db, pid, fid)
    if not scene or not file:
        raise NotFoundError("Cena ou vídeo não encontrado no projeto.")
    if not file["available"] or file["category"] != "video":
        raise ValidationError("Escolha um vídeo disponível no inventário.")
    root = Path(ensure_project_access_folder(project))
    path = resolve_under_root(root, file["rel_path"], must_exist=True)
    if category_for_extension(path.suffix) != "video":
        raise ValidationError("O arquivo escolhido não é um vídeo.")
    try:
        stat = path.stat()
    except OSError as exc:
        raise ConflictError(CHANGED) from exc
    key = (pid, sid, fid, str(path), stat.st_ino, stat.st_size, stat.st_mtime_ns)
    revision = hashlib.sha256(repr(key).encode()).hexdigest()
    if expected is not None and revision != expected:
        raise ConflictError(CHANGED)
    if file["size_bytes"] != stat.st_size or file["modified_at"] != iso_from_timestamp(stat.st_mtime):
        raise ConflictError(CHANGED)
    return root, path, revision, scene["code"]


def prepare(db, pid, sid, fid):
    _, path, revision, _ = source(db, pid, sid, fid)
    media.editing_tools()
    try:
        info = media.inspect_media_file(path)
    except OSError as exc:
        raise AppError("Não foi possível ler o vídeo.") from exc
    if not info or not info["video_codec"] or not info["duration_seconds"]:
        raise ValidationError("Não foi possível ler a duração. Confira o vídeo e o suporte a fd no FFprobe.")
    return {"revision": revision, "duration_ms": round(info["duration_seconds"] * 1000),
            "has_audio": info["has_audio"]}


def _encoding_args(mode, start, end, total, audio):
    # Os únicos valores interpolados são inteiros validados, convertidos para segundos.
    a, b = f"{start / 1000:.3f}", f"{end / 1000:.3f}"
    if mode == "keep" or start == 0 or end == total:
        left, right = ((start, end) if mode == "keep" else
                       (end, total) if start == 0 else (0, start))
        return ["-ss", f"{left / 1000:.3f}", "-i", "fd:", "-t", f"{(right-left)/1000:.3f}",
                "-map", "0:V:0", "-map", "0:a:0?", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    # Remover um trecho interno requer unir duas partes, com a mesma fronteira no áudio.
    filters = [f"[0:V:0]trim=end={a},setpts=PTS-STARTPTS[v0]",
               f"[0:V:0]trim=start={b},setpts=PTS-STARTPTS[v1]"]
    if audio:
        filters += [f"[0:a:0]atrim=end={a},asetpts=PTS-STARTPTS[a0]",
                    f"[0:a:0]atrim=start={b},asetpts=PTS-STARTPTS[a1]",
                    "[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][audio]"]
    else:
        filters.append("[v0][v1]concat=n=2:v=1:a=0[v]")
    filters.append("[v]pad=ceil(iw/2)*2:ceil(ih/2)*2[video]")
    args = ["-i", "fd:", "-filter_complex", ";".join(filters), "-map", "[video]"]
    return args + (["-map", "[audio]"] if audio else [])


def _encode(path, target, options, progress):
    _, binary = media.editing_tools()
    args = [binary, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "fd",
            *options, "-map_metadata", "-1", "-map_chapters", "-1", "-c:v", "libx264",
            "-threads", "2", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-f", "mp4", "fd:"]
    env = {k: v for k, v in os.environ.items() if k.upper() in
           {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "SYSTEMDRIVE"}}
    # Ambos descritores já estão abertos. O codificador não recebe caminhos do projeto.
    with path.open("rb") as handle, subprocess.Popen(
        args, stdin=handle, stdout=target, stderr=subprocess.DEVNULL, env=env, shell=False,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    ) as child:
        deadline = time.monotonic() + 1800
        try:
            while child.poll() is None:
                if time.monotonic() > deadline:
                    raise AppError("O corte excedeu 30 minutos. Experimente um trecho menor.")
                if progress.cancelled.wait(.15):
                    progress(0, 0)
            if child.returncode:
                raise AppError("Não foi possível converter o vídeo. Confira o formato, o espaço livre e o FFmpeg.")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()


def _produce(pid, sid, fid, revision, options, expected_ms, progress):
    db = get_db()
    root, path, _, code = source(db, pid, sid, fid, revision)
    progress(0, 0, "Gerando cópia MP4…")
    folder = resolve_under_root(root, OUTPUT)
    folder.mkdir(exist_ok=True)
    name = f"corte-{code}-{uuid4().hex[:10]}"
    relative = f"{OUTPUT}/{name}.mp4"
    temporary = resolve_under_root(root, f"{OUTPUT}/.{name}.tmp")
    target = resolve_under_root(root, relative)
    created = False
    published = False
    try:
        with temporary.open("xb") as output:
            created = True
            _encode(path, output, options, progress)
        progress(0, 0, "Conferindo duração e áudio…")
        info = media.inspect_media_file(temporary)
        if (not info or not info["video_codec"] or not info["duration_seconds"]
                or abs(info["duration_seconds"] * 1000 - expected_ms) > 250):
            raise AppError("A duração da cópia ficou fora do esperado. Confira as marcas e a mídia original.")
        progress.commit_point()
        db.execute("BEGIN IMMEDIATE")
        source(db, pid, sid, fid, revision)
        if resolve_under_root(root, relative) != target or resolve_under_root(
                root, temporary.relative_to(root).as_posix(), must_exist=True) != temporary:
            raise SecurityError("A pasta de saída mudou.")
        stat = temporary.stat()
        file_id = files_repo.insert_inventory_file(db, pid, {
            "rel_path": relative, "name": target.name, "extension": ".mp4", "category": "video",
            "size_bytes": stat.st_size, "modified_at": iso_from_timestamp(stat.st_mtime),
            "media_checked_at": now_iso(), **info,
        })
        scenes_repo.attach_cut(db, sid, file_id)
        activity_repo.log(db, pid, "cena", f"Corte salvo na cena {code}.",
                          {"scene_id": sid, "file_id": file_id, "source_id": fid})
        # No Windows rename se recusa a substituir um destino existente.
        if os.name == "nt":
            temporary.rename(target)
        else:
            os.link(temporary, target)
        published = True
        db.commit()
        return {"file_id": file_id, "scene_id": sid, "rel_path": relative,
                "duration_seconds": info["duration_seconds"]}
    except Exception:
        db.rollback()
        if published:
            target.unlink(missing_ok=True)
        raise
    finally:
        if created:
            temporary.unlink(missing_ok=True)


def start(app, db, pid, sid, fid, prepared, data):
    if data.get("revision") != prepared["revision"]:
        raise ConflictError(CHANGED)
    source(db, pid, sid, fid, prepared["revision"])
    total = prepared["duration_ms"]
    mode, start_ms, end_ms = validate_cut_payload(data, total)
    options = _encoding_args(mode, start_ms, end_ms, total, prepared["has_audio"])
    duration = end_ms - start_ms if mode == "keep" else total - (end_ms - start_ms)

    def run(progress):
        try:
            return _produce(pid, sid, fid, prepared["revision"], options, duration, progress)
        except (OSError, sqlite3.Error) as exc:
            raise AppError("Não foi possível salvar a cópia. Confira espaço e permissão na pasta do projeto.") from exc

    return app.extensions["job_manager"].start(pid, "scene_cut", "cuts", run, app)
