"""Regras de negócio dos projetos."""
from __future__ import annotations

import sqlite3
from ..security import ensure_project_access_folder

from ..errors import AppError, ConflictError, NotFoundError
from ..models import PROJECT_STATUS_LABELS, validate_project_payload
from ..repositories import activity_repo, projects_repo, scenes_repo, sequences_repo
from .progress import calculate_progress


def _serialize_project(db, project: dict) -> dict:
    item = dict(project)
    item["archived"] = bool(item.get("archived_at"))
    item["status_label"] = PROJECT_STATUS_LABELS.get(item.get("status"), item.get("status"))
    folder = item.get("folder_path")
    try:
        item["folder_exists"] = bool(folder and ensure_project_access_folder(item))
    except AppError:
        item["folder_exists"] = False
    return item


def require_project(db, project_id: int, *, allow_archived: bool = True) -> dict:
    project = projects_repo.get_project_raw(db, project_id)
    if not project:
        raise NotFoundError("Projeto não encontrado.")
    if project.get("archived_at") and not allow_archived:
        raise ConflictError("Este projeto está arquivado. Restaure o projeto antes de alterá-lo.")
    return project


def get_project_detail(db, project_id: int) -> dict:
    project = projects_repo.get_project(db, project_id)
    if not project:
        raise NotFoundError("Projeto não encontrado.")
    item = _serialize_project(db, project)
    scenes = scenes_repo.all_scenes(db, project_id)
    item["progress"] = calculate_progress(scenes, item.get("planned_duration_seconds"))
    item["sequences"] = sequences_repo.list_sequences(db, project_id)
    return item


def list_projects(db, include_archived: bool = False) -> list[dict]:
    return [_serialize_project(db, project) for project in projects_repo.list_projects(db, include_archived)]


def create_project(db, data, *, demo_key: str | None = None) -> dict:
    validated = validate_project_payload(data)
    try:
        project_id = projects_repo.create_project(db, validated, demo_key=demo_key)
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise ConflictError("Não foi possível criar o projeto: nome demonstrativo ou dado duplicado.") from exc
    activity_repo.log(db, project_id, "projeto", f"Projeto criado: {validated['name']}.")
    db.commit()
    return get_project_detail(db, project_id)


def update_project(db, project_id: int, data) -> dict:
    existing = require_project(db, project_id, allow_archived=False)
    validated = validate_project_payload(data, partial=True, existing=existing)
    projects_repo.update_project(db, project_id, validated)
    if "folder_path" in validated:
        message = "Pasta do projeto atualizada." if validated["folder_path"] else "Pasta do projeto removida."
    else:
        message = "Informações do projeto atualizadas."
    activity_repo.log(db, project_id, "projeto", message)
    db.commit()
    return get_project_detail(db, project_id)


def archive_project(db, project_id: int) -> dict:
    project = require_project(db, project_id)
    if project.get("archived_at"):
        return get_project_detail(db, project_id)
    projects_repo.set_archived(db, project_id, True)
    activity_repo.log(db, project_id, "projeto", "Projeto arquivado. Os arquivos originais não foram alterados.")
    db.commit()
    return get_project_detail(db, project_id)


def restore_project(db, project_id: int) -> dict:
    project = require_project(db, project_id)
    if not project.get("archived_at"):
        return get_project_detail(db, project_id)
    projects_repo.set_archived(db, project_id, False)
    activity_repo.log(db, project_id, "projeto", "Projeto restaurado.")
    db.commit()
    return get_project_detail(db, project_id)
