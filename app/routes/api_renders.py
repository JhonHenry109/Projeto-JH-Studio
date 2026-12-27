"""Rotas REST de renderizações."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db
from ..services import render_service
from .helpers import json_body

bp = Blueprint("api_renders", __name__, url_prefix="/api/projects/<int:project_id>/renders")


@bp.get("")
def list_renders(project_id: int):
    return jsonify({"renders": render_service.list_renders(get_db(), project_id)})


@bp.post("")
def create_render(project_id: int):
    return jsonify(render_service.create_render(get_db(), project_id, json_body())), 201


@bp.get("/<int:render_id>")
def get_render(project_id: int, render_id: int):
    return jsonify(render_service.get_render_detail(get_db(), project_id, render_id))


@bp.route("/<int:render_id>", methods=["PUT", "PATCH"])
def update_render(project_id: int, render_id: int):
    return jsonify(render_service.update_render(get_db(), project_id, render_id, json_body()))


@bp.patch("/<int:render_id>/status")
def update_render_status(project_id: int, render_id: int):
    return jsonify(render_service.update_render_status(get_db(), project_id, render_id, json_body()))


@bp.post("/<int:render_id>/inspect")
def inspect_render(project_id: int, render_id: int):
    return jsonify(render_service.inspect_render(get_db(), project_id, render_id))


@bp.delete("/<int:render_id>")
def delete_render(project_id: int, render_id: int):
    render_service.delete_render(get_db(), project_id, render_id)
    return jsonify({"ok": True})
