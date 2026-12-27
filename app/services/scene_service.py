"""Regras de negócio de cenas e sequências."""
from __future__ import annotations

import sqlite3

from ..errors import ConflictError, NotFoundError, ValidationError
from ..models import (
    SCENE_STATUSES,
    SCENE_STATUS_LABELS,
    validate_scene_payload,
    validate_sequence_update,
)
from ..repositories import activity_repo, files_repo, scenes_repo, sequences_repo
from .project_service import require_project


def _serialize_file(file: dict) -> dict:
    return file


def _validate_file_ids(db, project_id: int, file_ids: list[int]) -> None:
    if not file_ids:
        return
    found = files_repo.get_files_by_ids(db, project_id, file_ids)
    if len(found) != len(file_ids):
        raise ValidationError("Um ou mais arquivos selecionados não pertencem a este projeto.")


def list_scenes(db, project_id: int, filters: dict | None = None) -> list[dict]:
    require_project(db, project_id)
    filters = filters or {}
    status = filters.get("status") or None
    if status and status not in SCENE_STATUSES:
        raise ValidationError("Filtro de estado inválido.")
    return scenes_repo.list_scenes(
        db,
        project_id,
        status=status,
        chapter=filters.get("chapter") or None,
        query=(filters.get("q") or "").strip()[:120] or None,
        sort=filters.get("sort") or "start",
        order=filters.get("order") or "asc",
    )


def get_scene_detail(db, project_id: int, scene_id: int) -> dict:
    require_project(db, project_id)
    scene = scenes_repo.get_scene(db, project_id, scene_id)
    if not scene:
        raise NotFoundError("Cena não encontrada neste projeto.")
    scene["status_label"] = SCENE_STATUS_LABELS.get(scene["status"], scene["status"])
    scene["files"] = scenes_repo.get_scene_files(db, scene_id)
    scene["file_ids"] = [int(f["id"]) for f in scene["files"]]
    return scene


def _ensure_chapter_sequence(db, project_id: int, chapter: str | None) -> None:
    if chapter:
        sequences_repo.ensure_sequence(db, project_id, chapter)


def create_scene(db, project_id: int, data) -> dict:
    require_project(db, project_id, allow_archived=False)
    validated = validate_scene_payload(data)
    file_ids = validated.pop("file_ids", [])
    _validate_file_ids(db, project_id, file_ids)
    _ensure_chapter_sequence(db, project_id, validated["chapter"])
    try:
        scene_id = scenes_repo.create_scene(db, project_id, validated)
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Já existe uma cena com o identificador {validated['code']} neste projeto.") from exc
    scenes_repo.set_scene_files(db, scene_id, file_ids)
    activity_repo.log(
        db, project_id, "cena", f"Cena {validated['code']} criada: {validated['title']}.",
        {"scene_id": scene_id}
    )
    db.commit()
    return get_scene_detail(db, project_id, scene_id)


def update_scene(db, project_id: int, scene_id: int, data) -> dict:
    require_project(db, project_id, allow_archived=False)
    existing = scenes_repo.get_scene(db, project_id, scene_id)
    if not existing:
        raise NotFoundError("Cena não encontrada neste projeto.")
    validated = validate_scene_payload(data, partial=True, existing=existing)
    file_ids = validated.pop("file_ids", None)
    if file_ids is not None:
        _validate_file_ids(db, project_id, file_ids)
    _ensure_chapter_sequence(db, project_id, validated.get("chapter"))
    try:
        scenes_repo.update_scene(db, project_id, scene_id, validated)
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Já existe uma cena com o identificador {validated.get('code', existing['code'])} neste projeto.") from exc
    if file_ids is not None:
        scenes_repo.set_scene_files(db, scene_id, file_ids)
    if set(validated.keys()) == {"status"}:
        message = f"Cena {existing['code']} alterada para {SCENE_STATUS_LABELS.get(validated['status'], validated['status'])}."
    else:
        message = f"Cena {validated.get('code', existing['code'])} atualizada."
    activity_repo.log(db, project_id, "cena", message, {"scene_id": scene_id})
    db.commit()
    return get_scene_detail(db, project_id, scene_id)


def update_scene_status(db, project_id: int, scene_id: int, data) -> dict:
    if not isinstance(data, dict) or "status" not in data:
        raise ValidationError("Informe o novo estado da cena.")
    return update_scene(db, project_id, scene_id, {"status": data["status"]})


def delete_scene(db, project_id: int, scene_id: int) -> None:
    require_project(db, project_id, allow_archived=False)
    existing = scenes_repo.get_scene(db, project_id, scene_id)
    if not existing:
        raise NotFoundError("Cena não encontrada neste projeto.")
    scenes_repo.delete_scene(db, project_id, scene_id)
    activity_repo.log(db, project_id, "cena", f"Cena {existing['code']} excluída.", {"scene_id": scene_id})
    db.commit()


def list_sequences(db, project_id: int) -> list[dict]:
    require_project(db, project_id)
    return sequences_repo.list_sequences(db, project_id)


def update_sequences(db, project_id: int, data) -> list[dict]:
    require_project(db, project_id, allow_archived=False)
    items = validate_sequence_update(data)
    existing_names = {seq["name"] for seq in sequences_repo.list_sequences(db, project_id)}
    for item in items:
        if item["name"] not in existing_names:
            raise ValidationError(f"Sequência desconhecida: {item['name']}.")
    sequences_repo.update_settings(db, project_id, items)
    activity_repo.log(db, project_id, "sequencia", "Configuração de cobertura das sequências atualizada.")
    db.commit()
    return sequences_repo.list_sequences(db, project_id)
