"""Rotas REST de cenas e sequências."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from ..database import get_db
from ..services import scene_service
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


@bp.get("/sequences")
def list_sequences(project_id: int):
    return jsonify({"sequences": scene_service.list_sequences(get_db(), project_id)})


@bp.put("/sequences")
def update_sequences(project_id: int):
    return jsonify({"sequences": scene_service.update_sequences(get_db(), project_id, json_body())})
