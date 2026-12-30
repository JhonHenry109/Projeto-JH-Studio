"""Rotas comuns: sessão, saúde, dashboard e demonstração."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify, session

from .. import APP_IDENTIFIER, APP_VERSION
from ..database import get_db, schema_version
from ..errors import ConflictError, NotFoundError, ValidationError
from ..repositories import projects_repo
from ..security import csrf_token
from ..services import demo_service, project_service
from ..services.dashboard_service import get_dashboard
from ..services.media import ffprobe_available
from .helpers import json_body
from ..services.preferences import save_view

bp = Blueprint("api_common", __name__, url_prefix="/api")


@bp.patch("/preferences")
def update_preferences():
    return jsonify(save_view(json_body()))


@bp.get("/health")
def health():
    return jsonify(
        {
            "status": "ok",
            "aplicacao": "JH Studio",
            "identificador": APP_IDENTIFIER,
            "api": 1,
            "versao": APP_VERSION,
            "schema": schema_version(current_app.config["DATABASE"]),
            "ffprobe_disponivel": ffprobe_available(),
        }
    )


@bp.get("/csrf")
def csrf():
    return jsonify({"csrf_token": csrf_token()})


@bp.post("/active-project")
def set_active_project():
    data = json_body()
    project_id = data.get("project_id")
    if isinstance(project_id, bool) or not isinstance(project_id, int):
        raise ValidationError("Informe o identificador do projeto.")
    db = get_db()
    project = projects_repo.get_project_raw(db, project_id)
    if not project:
        raise NotFoundError("Projeto não encontrado.")
    if project.get("archived_at"):
        raise ConflictError("Projeto arquivado não pode ser definido como ativo. Restaure-o primeiro.")
    session["active_project_id"] = project_id
    return jsonify({"active_project_id": project_id})


@bp.get("/dashboard")
def dashboard():
    db = get_db()
    active_id = session.get("active_project_id")
    data = get_dashboard(db, active_id)
    if data.get("projeto_ativo"):
        session["active_project_id"] = data["projeto_ativo"]["id"]
    return jsonify(data)


@bp.get("/demo")
def demo_status():
    return jsonify(demo_service.demo_status(get_db()))


@bp.post("/demo/load")
def demo_load():
    result = demo_service.load_demo(get_db())
    session["active_project_id"] = result["project_id"]
    return jsonify(result), 201


@bp.delete("/demo")
def demo_remove():
    result = demo_service.remove_demo(get_db())
    if session.get("active_project_id") == result["project_id"]:
        session.pop("active_project_id", None)
    return jsonify(result)
