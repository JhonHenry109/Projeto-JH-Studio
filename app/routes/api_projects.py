"""Rotas REST de projetos."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db
from ..services import project_service
from .helpers import bool_query, json_body

bp = Blueprint("api_projects", __name__, url_prefix="/api/projects")


@bp.get("")
def list_projects():
    include_archived = bool_query("include_archived", False)
    return jsonify({"projects": project_service.list_projects(get_db(), include_archived)})


@bp.post("")
def create_project():
    project = project_service.create_project(get_db(), json_body())
    return jsonify(project), 201


@bp.get("/<int:project_id>")
def get_project(project_id: int):
    return jsonify(project_service.get_project_detail(get_db(), project_id))


@bp.route("/<int:project_id>", methods=["PUT", "PATCH"])
def update_project(project_id: int):
    project = project_service.update_project(get_db(), project_id, json_body())
    return jsonify(project)


@bp.post("/<int:project_id>/archive")
def archive_project(project_id: int):
    return jsonify(project_service.archive_project(get_db(), project_id))


@bp.post("/<int:project_id>/restore")
def restore_project(project_id: int):
    return jsonify(project_service.restore_project(get_db(), project_id))
