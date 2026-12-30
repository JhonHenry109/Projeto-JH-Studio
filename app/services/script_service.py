"""Importação de SRT, TXT e Markdown como material de referência."""
from __future__ import annotations

import re
from pathlib import Path

from flask import current_app

from ..errors import NotFoundError, ValidationError
from ..repositories import activity_repo, scripts_repo
from .project_service import require_project

SRT_TIME = re.compile(
    r"(?P<h1>\d{1,2}):(?P<m1>\d{2}):(?P<s1>\d{2})[,.](?P<ms1>\d{3})\s*-->\s*"
    r"(?P<h2>\d{1,2}):(?P<m2>\d{2}):(?P<s2>\d{2})[,.](?P<ms2>\d{3})"
)
ALLOWED_EXTENSIONS = {".srt": "srt", ".txt": "txt", ".md": "md", ".markdown": "md"}


def _seconds(hours: str, minutes: str, seconds: str, millis: str) -> float:
    return round(int(hours) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000, 3)


def _clock(seconds: float) -> str:
    total_ms = int(round(seconds * 1000))
    hours, rem = divmod(total_ms, 3_600_000)
    minutes, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def parse_srt(content: str) -> list[dict]:
    """Extrai blocos de legenda com tempos. Não cria cenas."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").strip()
    if not normalized:
        return []
    blocks: list[dict] = []
    for raw_block in re.split(r"\n\s*\n", normalized):
        lines = [line.rstrip() for line in raw_block.split("\n")]
        timing_index = None
        match = None
        for index, line in enumerate(lines):
            candidate = SRT_TIME.search(line)
            if candidate:
                timing_index = index
                match = candidate
                break
        if match is None or timing_index is None:
            continue
        start = _seconds(match.group("h1"), match.group("m1"), match.group("s1"), match.group("ms1"))
        end = _seconds(match.group("h2"), match.group("m2"), match.group("s2"), match.group("ms2"))
        if end < start:
            continue
        text = "\n".join(lines[timing_index + 1:]).strip()
        first_line = text.split("\n", 1)[0].strip() if text else ""
        blocks.append(
            {
                "index": len(blocks) + 1,
                "start_seconds": start,
                "end_seconds": end,
                "start_label": _clock(start),
                "end_label": _clock(end),
                "title": (first_line[:70] or f"Bloco {len(blocks) + 1}"),
                "text": text,
            }
        )
        if len(blocks) >= 2000:
            break
    return blocks


def parse_text(content: str, kind: str) -> list[dict]:
    normalized = content.replace("\r\n", "\n").replace("\r", "\n").lstrip("\ufeff").strip()
    if not normalized:
        return []
    raw_paragraphs = re.split(r"\n\s*\n", normalized)
    blocks: list[dict] = []
    for paragraph in raw_paragraphs:
        text = paragraph.strip()
        if not text:
            continue
        first_line = text.split("\n", 1)[0].strip()
        title = re.sub(r"^#{1,6}\s*", "", first_line)[:70] or f"Trecho {len(blocks) + 1}"
        blocks.append(
            {
                "index": len(blocks) + 1,
                "start_seconds": None,
                "end_seconds": None,
                "start_label": None,
                "end_label": None,
                "title": title,
                "text": text,
                "format": kind,
            }
        )
        if len(blocks) >= 500:
            break
    return blocks


def import_script(db, project_id: int, filename: str, raw_bytes: bytes) -> dict:
    require_project(db, project_id, allow_archived=False)
    if not raw_bytes:
        raise ValidationError("O arquivo enviado está vazio.")
    max_bytes = int(current_app.config.get("MAX_SCRIPT_BYTES", 512 * 1024))
    if len(raw_bytes) > max_bytes:
        raise ValidationError(f"O roteiro excede o limite de {max_bytes // 1024} KB.")
    raw_name = str(filename or "").strip()
    if "/" in raw_name or "\\" in raw_name or "\x00" in raw_name:
        raise ValidationError("Nome de arquivo inválido. Envie apenas o nome do arquivo, sem caminho.")
    clean_name = raw_name
    if not clean_name or clean_name in {".", ".."}:
        raise ValidationError("Nome de arquivo inválido.")
    if len(clean_name) > 180:
        raise ValidationError("O nome do arquivo é muito longo.")
    extension = Path(clean_name).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError("Formato não aceito. Importe arquivos .srt, .txt ou .md.")
    kind = ALLOWED_EXTENSIONS[extension]
    try:
        content = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            content = raw_bytes.decode("cp1252")
        except UnicodeDecodeError as exc:
            raise ValidationError("Não foi possível ler o texto. Salve o arquivo em UTF-8.") from exc
    if "\x00" in content:
        raise ValidationError("O arquivo deve conter apenas texto.")
    if not content.strip():
        raise ValidationError("O arquivo não contém texto.")
    blocks = parse_srt(content) if kind == "srt" else parse_text(content, kind)
    if not blocks:
        message = "Nenhum bloco de legenda com tempos válidos foi encontrado no SRT." if kind == "srt" else "Nenhum parágrafo de texto foi encontrado."
        raise ValidationError(message)
    import_id = scripts_repo.create_import(db, project_id, clean_name, kind, len(raw_bytes), content, blocks)
    activity_repo.log(
        db, project_id, "roteiro",
        f"Referência importada: {clean_name} ({len(blocks)} blocos).",
        {"script_id": import_id}
    )
    db.commit()
    return get_script_detail(db, project_id, import_id)


def list_scripts(db, project_id: int) -> list[dict]:
    require_project(db, project_id)
    return scripts_repo.list_imports(db, project_id)


def get_script_detail(db, project_id: int, import_id: int) -> dict:
    require_project(db, project_id)
    script = scripts_repo.get_import(db, project_id, import_id)
    if not script:
        raise NotFoundError("Material importado não encontrado neste projeto.")
    return script


def delete_script(db, project_id: int, import_id: int) -> None:
    require_project(db, project_id, allow_archived=False)
    script = scripts_repo.get_import(db, project_id, import_id)
    if not script:
        raise NotFoundError("Material importado não encontrado neste projeto.")
    scripts_repo.delete_import(db, project_id, import_id)
    activity_repo.log(db, project_id, "roteiro", f"Referência removida: {script['filename']}.")
    db.commit()
