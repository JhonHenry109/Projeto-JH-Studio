"""Rotas do inventário de arquivos e operações em segundo plano."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from ..database import get_db
from ..errors import ValidationError
from ..models import CATEGORY_LABELS, id_list_field
from ..security import ensure_project_access_folder
from ..services import inventory_service, project_service
from ..services.media import ffprobe_available
from .helpers import json_body

bp = Blueprint("api_inventory", __name__, url_prefix="/api/projects/<int:project_id>")


@bp.get("/files")
def list_files(project_id: int):
    category = request.args.get("category") or None
    if category and category not in CATEGORY_LABELS:
        raise ValidationError("Categoria de arquivo inválida.")
    availability = request.args.get("availability") or None
    if availability not in {None, "available", "missing"}:
        raise ValidationError("Filtro de disponibilidade inválido.")
    files = inventory_service.files_repo.list_files(
        get_db(),
        project_id,
        category=category,
        query=(request.args.get("q") or "").strip()[:120] or None,
        availability=availability,
    )
    project_service.require_project(get_db(), project_id)
    return jsonify({"files": files, "total": len(files), "ffprobe_disponivel": ffprobe_available()})


@bp.post("/inventory/scan")
def start_scan(project_id: int):
    db = get_db()
    data = json_body(optional=True)
    project = project_service.require_project(db, project_id, allow_archived=False)
    if "folder_path" in data:
        project_service.update_project(db, project_id, {"folder_path": data.get("folder_path")})
        project = project_service.require_project(db, project_id, allow_archived=False)
    ensure_project_access_folder(project)
    calculate = data.get("calculate_hashes", False)
    if type(calculate) is not bool:
        raise ValidationError("Opção de hash inválida.")
    app = current_app._get_current_object()
    manager = app.extensions["job_manager"]

    def target(progress):
        return inventory_service.scan_project(get_db(), project_id, calculate_hashes=calculate, progress=progress)

    job = manager.start(project_id, "inventory_scan", "inventory", target, app)
    return jsonify({"job": job}), 202


@bp.post("/inventory/hash")
def start_hash(project_id: int):
    db = get_db()
    data = json_body(optional=True)
    project_service.require_project(db, project_id, allow_archived=False)
    file_ids = id_list_field(data, "file_ids") if "file_ids" in data else None
    only_missing = data.get("only_missing", False)
    if type(only_missing) is not bool:
        raise ValidationError("Opção de hash inválida.")
    project = project_service.require_project(db, project_id, allow_archived=False)
    ensure_project_access_folder(project)
    app = current_app._get_current_object()
    manager = app.extensions["job_manager"]

    def target(progress):
        return inventory_service.hash_project_files(
            get_db(), project_id, file_ids=file_ids, only_missing=only_missing, progress=progress
        )

    job = manager.start(project_id, "inventory_hash", "inventory", target, app)
    return jsonify({"job": job}), 202


@bp.post("/inventory/cancel")
def cancel_inventory(project_id: int):
    project_service.require_project(get_db(), project_id)
    job_id = json_body().get("job_id")
    if not isinstance(job_id, str):
        raise ValidationError("Informe a operação em andamento.")
    manager = current_app.extensions["job_manager"]
    return jsonify({"job": manager.cancel(project_id, job_id)}), 202


@bp.get("/inventory/status")
def inventory_status(project_id: int):
    project_service.require_project(get_db(), project_id)
    manager = current_app.extensions["job_manager"]
    return jsonify({"job": manager.latest(project_id, scope="inventory")})


@bp.post("/files/<int:file_id>/probe")
def probe_file(project_id: int, file_id: int):
    result = inventory_service.probe_project_file(get_db(), project_id, file_id)
    return jsonify(result)
