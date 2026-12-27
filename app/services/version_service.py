"""Registro de versões e hashes associados."""
from __future__ import annotations

import sqlite3

from ..errors import ConflictError, NotFoundError, ValidationError
from ..models import VERSION_STATUS_LABELS, validate_version_payload
from ..repositories import activity_repo, files_repo, versions_repo
from .project_service import require_project


def _files_for_ids(db, project_id: int, file_ids: list[int]) -> list[dict]:
    found = files_repo.get_files_by_ids(db, project_id, file_ids)
    if len(found) != len(set(file_ids)):
        raise ValidationError("Um ou mais arquivos selecionados não pertencem a este projeto.")
    return found


def _version_detail(db, project_id: int, version: dict) -> dict:
    item = dict(version)
    item["status_label"] = VERSION_STATUS_LABELS.get(item["status"], item["status"])
    item["files"] = versions_repo.get_version_files(db, int(item["id"]))
    item["file_ids"] = [int(f["file_id"]) for f in item["files"] if f.get("file_id") is not None]
    item["hashed_count"] = sum(1 for f in item["files"] if f.get("sha256"))
    item["file_count"] = len(item["files"])
    return item


def list_versions(db, project_id: int) -> list[dict]:
    require_project(db, project_id)
    versions = versions_repo.list_versions(db, project_id)
    return [_version_detail(db, project_id, version) for version in versions]


def get_version_detail(db, project_id: int, version_id: int) -> dict:
    require_project(db, project_id)
    version = versions_repo.get_version(db, project_id, version_id)
    if not version:
        raise NotFoundError("Versão não encontrada neste projeto.")
    return _version_detail(db, project_id, version)


def create_version(db, project_id: int, data) -> dict:
    require_project(db, project_id, allow_archived=False)
    validated = validate_version_payload(data)
    file_ids = validated.pop("file_ids", [])
    files = _files_for_ids(db, project_id, file_ids)
    try:
        version_id = versions_repo.create_version(db, project_id, validated)
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Já existe uma versão chamada {validated['name']} neste projeto.") from exc
    for file in files:
        versions_repo.add_version_file(
            db, version_id, file["rel_path"], int(file["id"]), file.get("sha256"), file.get("size_bytes")
        )
    message = f"Versão {validated['name']} registrada com {len(files)} arquivo(s)."
    if any(not file.get("sha256") for file in files):
        message += " Alguns arquivos ainda não tinham hash registrado."
    activity_repo.log(db, project_id, "versao", message, {"version_id": version_id})
    db.commit()
    return get_version_detail(db, project_id, version_id)


def update_version(db, project_id: int, version_id: int, data) -> dict:
    require_project(db, project_id, allow_archived=False)
    existing = versions_repo.get_version(db, project_id, version_id)
    if not existing:
        raise NotFoundError("Versão não encontrada neste projeto.")
    if isinstance(data, dict) and "name" in data and data["name"].strip() != existing["name"]:
        raise ConflictError("O nome de uma versão registrada não pode ser sobrescrito. Crie uma nova versão.")
    validated = validate_version_payload(data, partial=True, existing=existing)
    validated.pop("file_ids", None)
    validated.pop("name", None)
    validated.pop("version_date", None)
    versions_repo.update_version(db, project_id, version_id, validated)
    activity_repo.log(db, project_id, "versao", f"Metadados da versão {existing['name']} atualizados.", {"version_id": version_id})
    db.commit()
    return get_version_detail(db, project_id, version_id)
