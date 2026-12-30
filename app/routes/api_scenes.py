"""Rotas REST de cenas e sequências."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request, send_file, session

from ..database import get_db
from ..errors import AppError, SecurityError, ValidationError
from ..services import cut_service, project_service, scene_service
from .helpers import json_body

bp = Blueprint("api_scenes", __name__, url_prefix="/api/projects/<int:project_id>")


@bp.get("/scenes")
def list_scenes(project_id: int):
    filters = {
        "status": request.args.get("status"),
        "chapter": request.args.get("chapter"),
        "q": request.args.get("q"),
        "sort": request.args.get("sort"),
        "order": request.args.get("order"),
    }
    return jsonify({"scenes": scene_service.list_scenes(get_db(), project_id, filters)})


@bp.post("/scenes")
def create_scene(project_id: int):
    return jsonify(scene_service.create_scene(get_db(), project_id, json_body())), 201


@bp.get("/scenes/<int:scene_id>")
def get_scene(project_id: int, scene_id: int):
    return jsonify(scene_service.get_scene_detail(get_db(), project_id, scene_id))


@bp.route("/scenes/<int:scene_id>", methods=["PUT", "PATCH"])
def update_scene(project_id: int, scene_id: int):
    return jsonify(scene_service.update_scene(get_db(), project_id, scene_id, json_body()))


@bp.patch("/scenes/<int:scene_id>/status")
def update_scene_status(project_id: int, scene_id: int):
    return jsonify(scene_service.update_scene_status(get_db(), project_id, scene_id, json_body()))


@bp.delete("/scenes/<int:scene_id>")
def delete_scene(project_id: int, scene_id: int):
    scene_service.delete_scene(get_db(), project_id, scene_id)
    return jsonify({"ok": True})


def _prepared_cut(project_id, scene_id, file_id):
    prepared = session.get("prepared_cut")
    if not prepared or prepared["source"] != [project_id, scene_id, file_id]:
        raise SecurityError("Escolha o vídeo novamente antes de cortar.")
    return prepared


@bp.post("/scenes/<int:scene_id>/cuts/<int:file_id>/prepare")
def prepare_cut(project_id, scene_id, file_id):
    info = cut_service.prepare(get_db(), project_id, scene_id, file_id)
    session["prepared_cut"] = {"source": [project_id, scene_id, file_id], **info}
    return jsonify(info)


@bp.get("/scenes/<int:scene_id>/cuts/<int:file_id>/preview")
def preview_cut(project_id, scene_id, file_id):
    prepared = _prepared_cut(project_id, scene_id, file_id)
    _, path, _, _ = cut_service.source(get_db(), project_id, scene_id, file_id, prepared["revision"])
    try:
        return send_file(path, conditional=True, etag=False)
    except OSError as exc:
        raise AppError("Não foi possível abrir a prévia.") from exc


@bp.post("/scenes/<int:scene_id>/cuts/<int:file_id>")
def export_cut(project_id, scene_id, file_id):
    info = _prepared_cut(project_id, scene_id, file_id)
    job = cut_service.start(current_app._get_current_object(), get_db(), project_id, scene_id,
                            file_id, info, json_body())
    return jsonify(job=job), 202


@bp.get("/cuts/status")
def cut_status(project_id):
    project_service.require_project(get_db(), project_id)
    return jsonify(job=current_app.extensions["job_manager"].latest(project_id, "cuts"))


@bp.post("/cuts/cancel")
def cancel_cut(project_id):
    project_service.require_project(get_db(), project_id)
    job_id = json_body().get("job_id")
    if not isinstance(job_id, str):
        raise ValidationError("Informe o corte em andamento.")
    return jsonify(job=current_app.extensions["job_manager"].cancel(project_id, job_id, scope="cuts")), 202


@bp.get("/sequences")
def list_sequences(project_id: int):
    return jsonify({"sequences": scene_service.list_sequences(get_db(), project_id)})


@bp.put("/sequences")
def update_sequences(project_id: int):
    return jsonify({"sequences": scene_service.update_sequences(get_db(), project_id, json_body())})
