"""Rotas do motor de validação."""
from __future__ import annotations

from flask import Blueprint, jsonify

from ..database import get_db
from ..services import validation_engine

bp = Blueprint("api_validations", __name__, url_prefix="/api/projects/<int:project_id>/validations")


@bp.get("")
def list_validations(project_id: int):
    return jsonify({"validations": validation_engine.list_validations(get_db(), project_id)})


@bp.post("/run")
def run_validation(project_id: int):
    validation = validation_engine.validate_project(get_db(), project_id)
    return jsonify(validation), 201


@bp.get("/latest")
def latest_validation(project_id: int):
    return jsonify({"validation": validation_engine.latest_validation(get_db(), project_id)})


@bp.get("/<int:validation_id>")
def get_validation(project_id: int, validation_id: int):
    return jsonify(validation_engine.get_validation(get_db(), project_id, validation_id))
