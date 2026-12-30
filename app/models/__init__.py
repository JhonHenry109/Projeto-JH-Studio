"""Validação e normalização de dados de entrada."""
from __future__ import annotations

import math
import re
from datetime import date, datetime, timezone
from typing import Any

from ..errors import ValidationError
from ..security import safe_rel_path, validate_project_folder

PROJECT_STATUSES = ("planejamento", "pre_producao", "producao", "pos_producao", "concluido", "pausado")
SCENE_STATUSES = ("planejada", "em_producao", "em_revisao", "concluida", "bloqueada")
VERSION_STATUSES = ("rascunho", "em_revisao", "aprovada", "publicada")
RENDER_STATUSES = ("planejada", "em_andamento", "concluida", "falhou", "cancelada")

PROJECT_STATUS_LABELS = {
    "planejamento": "Planejamento",
    "pre_producao": "Pré-produção",
    "producao": "Produção",
    "pos_producao": "Pós-produção",
    "concluido": "Concluído",
    "pausado": "Pausado",
}
SCENE_STATUS_LABELS = {
    "planejada": "Planejada",
    "em_producao": "Em produção",
    "em_revisao": "Em revisão",
    "concluida": "Concluída",
    "bloqueada": "Bloqueada",
}
VERSION_STATUS_LABELS = {
    "rascunho": "Rascunho",
    "em_revisao": "Em revisão",
    "aprovada": "Aprovada",
    "publicada": "Publicada",
}
RENDER_STATUS_LABELS = {
    "planejada": "Planejada",
    "em_andamento": "Em andamento",
    "concluida": "Concluída",
    "falhou": "Falhou",
    "cancelada": "Cancelada",
}
INSPECTION_LABELS = {
    "nao_verificado": "Não verificado",
    "aprovado": "Aprovado",
    "divergente": "Divergente",
    "ausente": "Arquivo ausente",
}
CATEGORY_LABELS = {
    "video": "Vídeo",
    "audio": "Áudio",
    "image": "Imagem",
    "document": "Documento",
    "subtitle": "Legenda",
    "script": "Roteiro",
    "blender": "Blender",
    "code": "Script/Código",
    "other": "Outro",
}
SEVERITY_LABELS = {"erro": "Erro", "aviso": "Aviso"}
VALIDATION_STATUS_LABELS = {
    "aprovado": "Aprovado",
    "aviso": "Aviso",
    "erro": "Erro",
    "nao_verificado": "Não verificado",
}
VALIDATION_STATUSES = ("aprovado", "aviso", "erro", "nao_verificado")


def _as_dict(data: Any) -> dict:
    if not isinstance(data, dict):
        raise ValidationError("Envie os dados em formato JSON.")
    return data


def text_field(
    data: dict,
    key: str,
    label: str,
    *,
    required: bool = False,
    max_len: int = 255,
    default: str = "",
    multiline: bool = False,
) -> str:
    if key not in data or data[key] is None:
        if required:
            raise ValidationError(f"Informe {label}.")
        return default
    value = data[key]
    if not isinstance(value, str):
        raise ValidationError(f"{label.capitalize()} deve ser texto.")
    value = value.strip()
    if not multiline:
        value = re.sub(r"[\r\n\t]+", " ", value)
    else:
        value = value.replace("\r\n", "\n").replace("\r", "\n")
    if required and not value:
        raise ValidationError(f"Informe {label}.")
    if len(value) > max_len:
        raise ValidationError(f"{label.capitalize()} deve ter no máximo {max_len} caracteres.")
    return value


def number_field(
    data: dict,
    key: str,
    label: str,
    *,
    required: bool = False,
    default: float | None = None,
    minimum: float = 0.0,
    maximum: float = 10**9,
    integer: bool = False,
) -> float | int | None:
    if key not in data or data[key] is None or data[key] == "":
        if required:
            raise ValidationError(f"Informe {label}.")
        return default
    raw = data[key]
    if isinstance(raw, bool):
        raise ValidationError(f"{label.capitalize()} deve ser um número.")
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{label.capitalize()} deve ser um número.") from exc
    if not math.isfinite(value):
        raise ValidationError(f"{label.capitalize()} deve ser um número finito.")
    if integer and not value.is_integer():
        raise ValidationError(f"{label.capitalize()} deve ser um número inteiro.")
    if value < minimum or value > maximum:
        raise ValidationError(f"{label.capitalize()} deve estar entre {minimum:g} e {maximum:g}.")
    return int(value) if integer else value


def choice_field(data: dict, key: str, label: str, choices: tuple[str, ...], *, default: str | None = None) -> str:
    if key not in data or data[key] is None or data[key] == "":
        if default is None:
            raise ValidationError(f"Informe {label}.")
        return default
    value = data[key]
    if not isinstance(value, str) or value not in choices:
        raise ValidationError(f"{label.capitalize()} inválido. Opções: {', '.join(choices)}.")
    return value


def id_list_field(data: dict, key: str = "file_ids", *, required: bool = False) -> list[int] | None:
    if key not in data:
        if required:
            raise ValidationError("Informe a lista de arquivos.")
        return None
    value = data[key]
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError("A lista de arquivos deve ser uma lista de identificadores.")
    if len(value) > 2000:
        raise ValidationError("Muitos arquivos selecionados.")
    result: list[int] = []
    seen = set()
    for item in value:
        if isinstance(item, bool) or not isinstance(item, int) or item <= 0:
            raise ValidationError("Identificador de arquivo inválido.")
        if item not in seen:
            seen.add(item)
            result.append(item)
    if len(result) > 2000:
        raise ValidationError("Muitos arquivos selecionados.")
    return result


def iso_datetime_field(data: dict, key: str, label: str, *, required: bool = False) -> str | None:
    if key not in data or data[key] is None or data[key] == "":
        if required:
            raise ValidationError(f"Informe {label}.")
        return None
    raw = data[key]
    if not isinstance(raw, str):
        raise ValidationError(f"{label.capitalize()} inválido.")
    try:
        parsed = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(f"{label.capitalize()} deve estar em formato de data e hora ISO 8601.") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    parsed = parsed.astimezone(timezone.utc).replace(microsecond=0)
    return parsed.isoformat().replace("+00:00", "Z")


def date_field(data: dict, key: str, label: str, *, required: bool = False, default: str | None = None) -> str | None:
    if key not in data or data[key] is None or data[key] == "":
        if required:
            raise ValidationError(f"Informe {label}.")
        return default
    raw = data[key]
    if not isinstance(raw, str):
        raise ValidationError(f"{label.capitalize()} inválida.")
    try:
        parsed = date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise ValidationError(f"{label.capitalize()} deve usar o formato AAAA-MM-DD.") from exc
    return parsed.isoformat()


def validate_project_payload(data: Any, *, partial: bool = False, existing: dict | None = None) -> dict:
    data = _as_dict(data)
    existing = existing or {}
    if partial and not existing:
        raise ValidationError("Projeto não encontrado para atualização.")
    allowed = {"name", "folder_path", "description", "objectives", "status", "fps", "planned_duration_seconds"}
    if not partial:
        unknown = set(data) - allowed
        if unknown:
            raise ValidationError(f"Campo não reconhecido: {sorted(unknown)[0]}.")
    result: dict[str, Any] = {}
    if not partial or "name" in data:
        result["name"] = text_field(data, "name", "o nome do projeto", required=True, max_len=120)
    if not partial or "folder_path" in data:
        raw_folder = data.get("folder_path")
        if raw_folder is not None and not isinstance(raw_folder, str):
            raise ValidationError("O caminho da pasta deve ser texto.")
        try:
            result["folder_path"] = validate_project_folder(raw_folder)
        except ValidationError:
            raise
    if not partial or "description" in data:
        result["description"] = text_field(data, "description", "a descrição", max_len=4000, multiline=True, default="")
    if not partial or "objectives" in data:
        result["objectives"] = text_field(data, "objectives", "os objetivos", max_len=4000, multiline=True, default="")
    if not partial or "status" in data:
        result["status"] = choice_field(data, "status", "estado do projeto", PROJECT_STATUSES, default="planejamento")
    if not partial or "fps" in data:
        result["fps"] = number_field(data, "fps", "FPS", default=None, minimum=1, maximum=240, integer=True)
    if not partial or "planned_duration_seconds" in data:
        planned = number_field(
            data, "planned_duration_seconds", "duração planejada", default=None, minimum=0, maximum=10**7
        )
        if planned == 0:
            planned = None
        result["planned_duration_seconds"] = planned
    return result


def validate_cut_payload(data, duration_ms: int) -> tuple[str, int, int]:
    data = _as_dict(data)
    mode = data.get("mode")
    start, end = data.get("start_ms"), data.get("end_ms")
    if mode not in ("keep", "remove"):
        raise ValidationError("Selecione o que fazer com o trecho.")
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= duration_ms:
        raise ValidationError("Confira as marcas de início e fim no vídeo.")
    if end - start < 100 or duration_ms - (end - start) < (100 if mode == "remove" else 1):
        raise ValidationError("Marque pelo menos 0,1 segundo e deixe uma parte do vídeo fora da seleção.")
    return mode, start, end


def validate_scene_payload(data: Any, *, partial: bool = False, existing: dict | None = None) -> dict:
    data = _as_dict(data)
    existing = existing or {}
    result: dict[str, Any] = {}
    if not partial or "code" in data:
        code = text_field(data, "code", "o identificador da cena", required=True, max_len=20).upper()
        if not re.fullmatch(r"[A-Z0-9][A-Z0-9_-]{0,19}", code):
            raise ValidationError("O identificador da cena deve usar letras, números, hífen ou sublinhado (até 20 caracteres).")
        result["code"] = code
    if not partial or "title" in data:
        result["title"] = text_field(data, "title", "o título da cena", required=True, max_len=160)
    if not partial or "description" in data:
        result["description"] = text_field(data, "description", "a descrição", max_len=4000, multiline=True, default="")
    if not partial or "chapter" in data:
        chapter = text_field(data, "chapter", "o capítulo", max_len=120, default="Sem capítulo")
        result["chapter"] = chapter or "Sem capítulo"
    if not partial or "start_seconds" in data:
        result["start_seconds"] = number_field(
            data, "start_seconds", "o início da cena", required=True, minimum=0, maximum=10**7
        )
    if not partial or "end_seconds" in data:
        result["end_seconds"] = number_field(
            data, "end_seconds", "o fim da cena", required=True, minimum=0, maximum=10**7
        )
    merged_start = result.get("start_seconds", existing.get("start_seconds"))
    merged_end = result.get("end_seconds", existing.get("end_seconds"))
    if merged_start is not None and merged_end is not None and merged_end <= merged_start:
        raise ValidationError("O fim da cena deve ser maior que o início.")
    if not partial or "technique" in data:
        result["technique"] = text_field(data, "technique", "a técnica audiovisual", max_len=160, default="")
    if not partial or "narrative_excerpt" in data:
        result["narrative_excerpt"] = text_field(
            data, "narrative_excerpt", "o trecho narrativo", max_len=20000, multiline=True, default=""
        )
    if not partial or "status" in data:
        result["status"] = choice_field(data, "status", "estado da cena", SCENE_STATUSES, default="planejada")
    if not partial or "notes" in data:
        result["notes"] = text_field(data, "notes", "as observações", max_len=4000, multiline=True, default="")
    file_ids = id_list_field(data, "file_ids")
    if file_ids is not None:
        result["file_ids"] = file_ids
    return result


def validate_version_payload(data: Any, *, partial: bool = False, existing: dict | None = None) -> dict:
    data = _as_dict(data)
    existing = existing or {}
    result: dict[str, Any] = {}
    if not partial or "name" in data:
        result["name"] = text_field(data, "name", "o nome da versão", required=True, max_len=60)
    if not partial or "version_date" in data:
        result["version_date"] = date_field(data, "version_date", "data da versão", default=None)
        if not result["version_date"]:
            result["version_date"] = date.today().isoformat()
    if not partial or "description" in data:
        result["description"] = text_field(data, "description", "a descrição", max_len=2000, multiline=True, default="")
    if not partial or "changes" in data:
        result["changes"] = text_field(
            data, "changes", "as alterações", max_len=4000, multiline=True, default=""
        )
    if not partial or "status" in data:
        result["status"] = choice_field(data, "status", "estado da versão", VERSION_STATUSES, default="rascunho")
    if not partial or "notes" in data:
        result["notes"] = text_field(data, "notes", "as observações", max_len=4000, multiline=True, default="")
    if not partial or "file_ids" in data:
        ids = id_list_field(data, "file_ids")
        result["file_ids"] = ids or []
    return result


def validate_checkpoint_payload(data: Any) -> dict:
    data = _as_dict(data)
    version_id = number_field(data, "version_id", "a versão", required=True, minimum=1, integer=True)
    name = text_field(data, "name", "o nome do checkpoint", required=True, max_len=80)
    notes = text_field(data, "notes", "as observações", max_len=4000, multiline=True, default="")
    file_ids = id_list_field(data, "file_ids")
    return {"version_id": version_id, "name": name, "notes": notes, "file_ids": file_ids}


def validate_render_payload(data: Any, *, partial: bool = False, existing: dict | None = None) -> dict:
    data = _as_dict(data)
    existing = existing or {}
    result: dict[str, Any] = {}
    if not partial or "scene_id" in data:
        result["scene_id"] = number_field(data, "scene_id", "a cena", default=None, minimum=1, integer=True)
    if not partial or "output_rel_path" in data:
        raw = data.get("output_rel_path")
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            result["output_rel_path"] = ""
        elif not isinstance(raw, str):
            raise ValidationError("O arquivo de saída deve ser um caminho relativo em texto.")
        else:
            result["output_rel_path"] = safe_rel_path(raw, field_label="arquivo de saída")
    if not partial or "tool" in data:
        result["tool"] = text_field(data, "tool", "a ferramenta utilizada", max_len=120, default="")
    if not partial or "started_at" in data:
        result["started_at"] = iso_datetime_field(data, "started_at", "data de início")
    if not partial or "finished_at" in data:
        result["finished_at"] = iso_datetime_field(data, "finished_at", "data de conclusão")
    if not partial or "status" in data:
        result["status"] = choice_field(data, "status", "estado da renderização", RENDER_STATUSES, default="planejada")
    if not partial or "reported_duration_seconds" in data:
        result["reported_duration_seconds"] = number_field(
            data, "reported_duration_seconds", "duração informada", default=None, minimum=0, maximum=10**7
        )
    if not partial or "notes" in data:
        result["notes"] = text_field(data, "notes", "as observações", max_len=4000, multiline=True, default="")
    started = result.get("started_at", existing.get("started_at"))
    finished = result.get("finished_at", existing.get("finished_at"))
    if started and finished and finished < started:
        raise ValidationError("A data de conclusão não pode ser anterior à data de início.")
    return result


def validate_sequence_update(data: Any) -> list[dict]:
    data = _as_dict(data)
    items = data.get("sequences")
    if not isinstance(items, list):
        raise ValidationError("Envie a lista de sequências.")
    result = []
    for item in items:
        if not isinstance(item, dict):
            raise ValidationError("Sequência inválida.")
        name = text_field(item, "name", "o nome da sequência", required=True, max_len=120)
        continuous = item.get("continuous", False)
        allow_overlaps = item.get("allow_overlaps", False)
        if not isinstance(continuous, bool) or not isinstance(allow_overlaps, bool):
            raise ValidationError("As opções de cobertura devem ser verdadeiro ou falso.")
        if allow_overlaps and not continuous:
            raise ValidationError("Sobreposições permitidas só fazem sentido em sequência com cobertura contínua.")
        result.append({"name": name, "continuous": continuous, "allow_overlaps": allow_overlaps})
    return result
