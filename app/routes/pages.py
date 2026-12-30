"""Rotas das páginas HTML."""
from __future__ import annotations

from flask import Blueprint, redirect, render_template, session, url_for

from ..database import get_db
from ..services import project_service
from ..security import csrf_token
from ..services.preferences import read_view

bp = Blueprint("pages", __name__)


def _nav_projects(db) -> list[dict]:
    return project_service.list_projects(db, include_archived=True)


def _base_context(db, page: str, title: str, active_section: str, active_project: dict | None) -> dict:
    return {
        "page": page,
        "studio_view": read_view(),
        "title": title,
        "active_section": active_section,
        "active_project": active_project,
        "nav_projects": _nav_projects(db),
        "csrf_token": csrf_token(),
    }


def _context_without_project(page: str, title: str, active_section: str) -> dict:
    db = get_db()
    projects = _nav_projects(db)
    active_id = session.get("active_project_id") or read_view().get("project")
    candidate = next((item for item in projects if item["id"] == active_id and not item["archived"]), None)
    if candidate is None:
        candidate = next((item for item in projects if not item["archived"]), None)
    active_project = None
    if candidate is not None:
        session["active_project_id"] = candidate["id"]
        active_project = project_service.get_project_detail(db, int(candidate["id"]))
    return _base_context(db, page, title, active_section, active_project)


def _project_context(project_id: int, page: str, title: str, section: str) -> dict:
    db = get_db()
    active_project = project_service.get_project_detail(db, project_id)
    session["active_project_id"] = project_id
    return _base_context(db, page, title, section, active_project)


@bp.get("/")
def dashboard_page():
    return render_template("dashboard.html", **_context_without_project("dashboard", "Visão geral", "dashboard"))


@bp.get("/projetos")
def projects_page():
    return render_template("projects.html", **_context_without_project("projects", "Projetos", "projects"))


@bp.get("/projetos/<int:project_id>")
def project_root(project_id: int):
    project_service.get_project_detail(get_db(), project_id)
    return redirect(url_for("pages.scenes_page", project_id=project_id))


@bp.get("/projetos/<int:project_id>/cenas")
def scenes_page(project_id: int):
    return render_template("scenes.html", **_project_context(project_id, "scenes", "Cenas", "scenes"))


@bp.get("/projetos/<int:project_id>/roteiros")
def scripts_page(project_id: int):
    return render_template("scripts.html", **_project_context(project_id, "scripts", "Roteiros e legendas", "scripts"))


@bp.get("/projetos/<int:project_id>/arquivos")
def files_page(project_id: int):
    return render_template("files.html", **_project_context(project_id, "files", "Arquivos", "files"))


@bp.get("/projetos/<int:project_id>/versoes")
def versions_page(project_id: int):
    return render_template("versions.html", **_project_context(project_id, "versions", "Versões", "versions"))


@bp.get("/projetos/<int:project_id>/checkpoints")
def checkpoints_page(project_id: int):
    return render_template("checkpoints.html", **_project_context(project_id, "checkpoints", "Checkpoints", "checkpoints"))


@bp.get("/projetos/<int:project_id>/renderizacoes")
def renders_page(project_id: int):
    return render_template("renders.html", **_project_context(project_id, "renders", "Renderizações", "renders"))


@bp.get("/projetos/<int:project_id>/validacao")
def validation_page(project_id: int):
    return render_template("validation.html", **_project_context(project_id, "validation", "Validação", "validation"))


@bp.get("/projetos/<int:project_id>/relatorios")
def reports_page(project_id: int):
    return render_template("reports.html", **_project_context(project_id, "reports", "Relatórios e IA", "reports"))
