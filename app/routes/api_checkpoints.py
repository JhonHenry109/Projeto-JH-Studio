"""Rotas REST de checkpoints."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db
from ..services import checkpoint_service
from .helpers import json_body

bp = Blueprint("api_checkpoints", __name__, url_prefix="/api/projects/<int:project_id>/checkpoints")


@bp.get("")
def list_checkpoints(project_id: int):
    return jsonify({"checkpoints": checkpoint_service.list_checkpoints(get_db(), project_id)})


@bp.post("")
def create_checkpoint(project_id: int):
    checkpoint = checkpoint_service.create_checkpoint(get_db(), project_id, json_body())
    return jsonify(checkpoint), 201


@bp.get("/<int:checkpoint_id>")
def get_checkpoint(project_id: int, checkpoint_id: int):
    return jsonify(checkpoint_service.get_checkpoint_detail(get_db(), project_id, checkpoint_id))


@bp.post("/<int:checkpoint_id>/verify")
def verify_checkpoint(project_id: int, checkpoint_id: int):
    return jsonify(checkpoint_service.verify_checkpoint(get_db(), project_id, checkpoint_id))
