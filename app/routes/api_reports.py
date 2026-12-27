"""Rotas de relatórios e do contexto para IA."""
from __future__ import annotations

from flask import Blueprint, Response, jsonify, request

from ..database import get_db
from ..services import report_service
from .helpers import bool_query

bp = Blueprint("api_reports", __name__, url_prefix="/api/projects/<int:project_id>/reports")


@bp.get("/preview")
def preview_report(project_id: int):
    fmt = request.args.get("format", "md")
    include_paths = bool_query("include_paths", False)
    report = report_service.generate_report(get_db(), project_id, fmt, include_paths=include_paths)
    return jsonify(
        {
            "format": report["format"],
            "content": report["content"],
            "filename": report["filename"],
            "include_paths": include_paths,
        }
    )


@bp.get("/export")
def export_report(project_id: int):
    fmt = request.args.get("format", "md")
    include_paths = bool_query("include_paths", False)
    report = report_service.generate_report(get_db(), project_id, fmt, include_paths=include_paths)
    response = Response(report["content"], mimetype=report["mimetype"])
    response.headers["Content-Disposition"] = f'attachment; filename="{report["filename"]}"'
    return response
