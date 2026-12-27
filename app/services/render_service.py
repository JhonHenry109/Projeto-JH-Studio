"""Registro manual de renderizações e inspeção técnica com FFprobe."""
from __future__ import annotations

from ..errors import AppError, NotFoundError, ValidationError
from ..models import INSPECTION_LABELS, RENDER_STATUS_LABELS, validate_render_payload
from ..repositories import activity_repo, renders_repo, scenes_repo
from ..security import ensure_project_access_folder, resolve_under_root
from ..utils import now_iso
from .media import ffprobe_available, inspect_media_file
from .project_service import require_project

INSPECTION_ACTIONS = {
    "aprovado": "A inspeção técnica encontrou um arquivo de mídia válido e compatível com a duração informada.",
    "divergente": "A duração informada difere da duração medida pelo FFprobe. Confira o relatório da renderização.",
    "ausente": "O arquivo de saída não existe na pasta do projeto. Verifique o caminho ou o estado da renderização.",
    "nao_verificado": "A inspeção técnica não foi concluída. Confira a mensagem da inspeção.",
}


def _inspect_render(db, project_id: int, render: dict) -> tuple[str, dict, str | None]:
    rel_path = (render.get("output_rel_path") or "").strip()
    if not rel_path:
        return "nao_verificado", {"mensagem": "Nenhum arquivo de saída informado para inspeção."}, None
    project = require_project(db, project_id)
    folder = project.get("folder_path")
    if not folder:
        return "nao_verificado", {"mensagem": "Pasta do projeto não configurada. A inspeção não foi executada."}, None
    try:
        root = ensure_project_access_folder(project)
        target = resolve_under_root(root, rel_path)
    except AppError as exc:
        return "nao_verificado", {"mensagem": exc.message}, None
    if not target.is_file():
        return "ausente", {
            "mensagem": "Arquivo de saída não encontrado na pasta do projeto.",
            "caminho_relativo": rel_path,
        }, now_iso()
    if not ffprobe_available():
        return "nao_verificado", {
            "mensagem": "FFprobe indisponível. O arquivo existe, mas não foi possível medir a mídia.",
            "caminho_relativo": rel_path,
        }, now_iso()
    media = inspect_media_file(target)
    if not media or not media.get("duration_seconds"):
        return "nao_verificado", {
            "mensagem": "O FFprobe não encontrou uma mídia válida com duração neste arquivo.",
            "caminho_relativo": rel_path,
        }, now_iso()
    duration = float(media["duration_seconds"])
    reported = render.get("reported_duration_seconds")
    difference = None
    status = "aprovado"
    message = "Arquivo de saída lido pelo FFprobe."
    if reported is not None:
        difference = round(abs(duration - float(reported)), 3)
        tolerance = max(0.5, 0.02 * max(duration, float(reported)))
        if difference > tolerance:
            status = "divergente"
            message = f"Duração medida ({duration:.3f}s) difere da informada ({float(reported):.3f}s)."
        else:
            message = "Duração medida pelo FFprobe é compatível com a duração informada."
    inspection = {
        "mensagem": message,
        "caminho_relativo": rel_path,
        "duracao_medida_segundos": duration,
        "duracao_informada_segundos": reported,
        "diferenca_segundos": difference,
        "media": media,
    }
    return status, inspection, now_iso()


def _serialize_render(render: dict) -> dict:
    item = dict(render)
    item["status_label"] = RENDER_STATUS_LABELS.get(item["status"], item["status"])
    inspection = item.get("inspection") or {}
    item["inspection_label"] = INSPECTION_LABELS.get(item["inspection_status"], item["inspection_status"])
    item["inspection_message"] = inspection.get("mensagem", "Ainda não inspecionado.")
    return item


def _apply_inspection(db, project_id: int, render_id: int, render: dict) -> None:
    status, inspection, inspected_at = _inspect_render(db, project_id, render)
    renders_repo.set_inspection(db, project_id, render_id, status, inspection, inspected_at)


def _require_scene(db, project_id: int, scene_id: int | None) -> None:
    if scene_id is None:
        return
    if not scenes_repo.get_scene(db, project_id, scene_id):
        raise ValidationError("A cena selecionada não pertence a este projeto.")


def list_renders(db, project_id: int) -> list[dict]:
    require_project(db, project_id)
    return [_serialize_render(render) for render in renders_repo.list_renders(db, project_id)]


def get_render_detail(db, project_id: int, render_id: int) -> dict:
    require_project(db, project_id)
    render = renders_repo.get_render(db, project_id, render_id)
    if not render:
        raise NotFoundError("Renderização não encontrada neste projeto.")
    return _serialize_render(render)


def create_render(db, project_id: int, data) -> dict:
    require_project(db, project_id, allow_archived=False)
    validated = validate_render_payload(data)
    _require_scene(db, project_id, validated.get("scene_id"))
    render_id = renders_repo.create_render(db, project_id, validated)
    render = renders_repo.get_render(db, project_id, render_id)
    _apply_inspection(db, project_id, render_id, render)
    message = f"Renderização registrada para {render.get('scene_code') or 'projeto'} ({render.get('tool') or 'ferramenta não informada'})."
    activity_repo.log(db, project_id, "renderizacao", message, {"render_id": render_id})
    db.commit()
    return get_render_detail(db, project_id, render_id)


def update_render(db, project_id: int, render_id: int, data) -> dict:
    require_project(db, project_id, allow_archived=False)
    existing = renders_repo.get_render(db, project_id, render_id)
    if not existing:
        raise NotFoundError("Renderização não encontrada neste projeto.")
    validated = validate_render_payload(data, partial=True, existing=existing)
    if "scene_id" in validated:
        _require_scene(db, project_id, validated["scene_id"])
    renders_repo.update_render(db, project_id, render_id, validated)
    render = renders_repo.get_render(db, project_id, render_id)
    _apply_inspection(db, project_id, render_id, render)
    if set(validated.keys()) == {"status"}:
        message = f"Renderização de {render.get('scene_code') or 'projeto'} alterada para {RENDER_STATUS_LABELS.get(render['status'], render['status'])}."
    else:
        message = f"Renderização de {render.get('scene_code') or 'projeto'} atualizada."
    activity_repo.log(db, project_id, "renderizacao", message, {"render_id": render_id})
    db.commit()
    return get_render_detail(db, project_id, render_id)


def update_render_status(db, project_id: int, render_id: int, data) -> dict:
    if not isinstance(data, dict) or "status" not in data:
        raise ValidationError("Informe o novo estado da renderização.")
    return update_render(db, project_id, render_id, {"status": data["status"]})


def inspect_render(db, project_id: int, render_id: int) -> dict:
    require_project(db, project_id, allow_archived=False)
    render = renders_repo.get_render(db, project_id, render_id)
    if not render:
        raise NotFoundError("Renderização não encontrada neste projeto.")
    _apply_inspection(db, project_id, render_id, render)
    activity_repo.log(
        db, project_id, "renderizacao",
        f"Inspeção técnica da renderização de {render.get('scene_code') or 'projeto'} executada.",
        {"render_id": render_id},
    )
    db.commit()
    return get_render_detail(db, project_id, render_id)


def delete_render(db, project_id: int, render_id: int) -> None:
    require_project(db, project_id, allow_archived=False)
    render = renders_repo.get_render(db, project_id, render_id)
    if not render:
        raise NotFoundError("Renderização não encontrada neste projeto.")
    renders_repo.delete_render(db, project_id, render_id)
    activity_repo.log(db, project_id, "renderizacao", "Registro de renderização excluído.", {"render_id": render_id})
    db.commit()
