"""Rotas de importação de roteiros e legendas."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from ..database import get_db
from ..errors import ValidationError
from ..services import script_service

bp = Blueprint("api_scripts", __name__, url_prefix="/api/projects/<int:project_id>/scripts")


@bp.get("")
def list_scripts(project_id: int):
    return jsonify({"scripts": script_service.list_scripts(get_db(), project_id)})


@bp.post("/import")
def import_script(project_id: int):
    upload = request.files.get("file")
    if upload is None or not upload.filename:
        raise ValidationError("Selecione um arquivo .srt, .txt ou .md para importar.")
    raw = upload.read(current_app.config['MAX_SCRIPT_BYTES'] + 1)
    script = script_service.import_script(get_db(), project_id, upload.filename, raw)
    return jsonify(script), 201


@bp.get("/<int:import_id>")
def get_script(project_id: int, import_id: int):
    return jsonify(script_service.get_script_detail(get_db(), project_id, import_id))


@bp.delete("/<int:import_id>")
def delete_script(project_id: int, import_id: int):
    script_service.delete_script(get_db(), project_id, import_id)
    return jsonify({"ok": True})
