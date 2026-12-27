"""Rotas REST de versões."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db
from ..services import version_service
from .helpers import json_body

bp = Blueprint("api_versions", __name__, url_prefix="/api/projects/<int:project_id>/versions")


@bp.get("")
def list_versions(project_id: int):
    return jsonify({"versions": version_service.list_versions(get_db(), project_id)})


@bp.post("")
def create_version(project_id: int):
    return jsonify(version_service.create_version(get_db(), project_id, json_body())), 201


@bp.get("/<int:version_id>")
def get_version(project_id: int, version_id: int):
    return jsonify(version_service.get_version_detail(get_db(), project_id, version_id))


@bp.route("/<int:version_id>", methods=["PUT", "PATCH"])
def update_version(project_id: int, version_id: int):
    return jsonify(version_service.update_version(get_db(), project_id, version_id, json_body()))
