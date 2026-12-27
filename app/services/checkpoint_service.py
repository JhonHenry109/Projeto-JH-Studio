"""Checkpoints: registro de estado, manifesto e verificação posterior."""
from __future__ import annotations

import sqlite3

from ..errors import ConflictError, NotFoundError, ValidationError
from ..models import SCENE_STATUS_LABELS, validate_checkpoint_payload
from ..repositories import (
    activity_repo,
    checkpoints_repo,
    files_repo,
    scenes_repo,
    validations_repo,
    versions_repo,
)
from ..security import ensure_project_access_folder
from ..utils import now_iso
from .inventory_service import inspect_file_against_hash
from .progress import calculate_progress
from .project_service import require_project

VERIFICATION_LABELS = {
    "integro": "Íntegro",
    "parcial": "Parcial (sem hash em alguns arquivos)",
    "falha": "Falha de integridade",
    "sem_arquivos": "Sem arquivos no manifesto",
}


def _pending_list(db, project_id: int, scenes: list[dict]) -> list[str]:
    pending = [
        f"{scene['code']} — {scene['title']} ({SCENE_STATUS_LABELS.get(scene['status'], scene['status'])})"
        for scene in scenes
        if scene["status"] != "concluida"
    ]
    latest_validation = validations_repo.latest_validation(db, project_id)
    if latest_validation and latest_validation["issues"]:
        errors = latest_validation["summary"].get("errors", 0)
        warnings = latest_validation["summary"].get("warnings", 0)
        pending.append(f"Validação mais recente: {errors} erro(s) e {warnings} aviso(s) a revisar.")
    return pending


def create_checkpoint(db, project_id: int, data) -> dict:
    project = require_project(db, project_id, allow_archived=False)
    validated = validate_checkpoint_payload(data)
    version = versions_repo.get_version(db, project_id, validated["version_id"])
    if not version:
        raise ValidationError("A versão selecionada não pertence a este projeto.")
    manifest: list[dict] = []
    if validated["file_ids"] is None:
        for item in versions_repo.get_version_files(db, validated["version_id"]):
            file_id = item.get("file_id")
            inventory_file = files_repo.get_file(db, project_id, int(file_id)) if file_id else None
            if inventory_file is None:
                inventory_file = files_repo.get_file_by_rel(db, project_id, item["rel_path"])
            sha256 = item.get("sha256") or (inventory_file.get("sha256") if inventory_file else None)
            manifest.append(
                {
                    "file_id": int(inventory_file["id"]) if inventory_file else None,
                    "rel_path": item["rel_path"],
                    "sha256": sha256,
                    "size_bytes": item.get("size_bytes"),
                }
            )
    else:
        files = files_repo.get_files_by_ids(db, project_id, validated["file_ids"])
        if len(files) != len(set(validated["file_ids"])):
            raise ValidationError("Um ou mais arquivos selecionados não pertencem a este projeto.")
        manifest = [
            {
                "file_id": int(file["id"]),
                "rel_path": file["rel_path"],
                "sha256": file.get("sha256"),
                "size_bytes": file.get("size_bytes"),
            }
            for file in files
        ]
    scenes = scenes_repo.all_scenes(db, project_id)
    progress = calculate_progress(scenes, project.get("planned_duration_seconds"))
    scene_snapshot = [
        {
            "id": int(scene["id"]),
            "code": scene["code"],
            "title": scene["title"],
            "chapter": scene["chapter"],
            "start_seconds": scene["start_seconds"],
            "end_seconds": scene["end_seconds"],
            "status": scene["status"],
            "file_count": scene["file_count"],
        }
        for scene in scenes
    ]
    payload = {
        "version_id": validated["version_id"],
        "name": validated["name"],
        "notes": validated["notes"],
        "scene_snapshot": scene_snapshot,
        "progress": progress,
        "pending": _pending_list(db, project_id, scenes),
    }
    try:
        checkpoint_id = checkpoints_repo.create_checkpoint(db, project_id, payload)
    except sqlite3.IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Já existe um checkpoint chamado {validated['name']} neste projeto.") from exc
    for entry in manifest:
        checkpoints_repo.add_checkpoint_file(
            db, checkpoint_id, entry["file_id"], entry["rel_path"], entry["sha256"], entry["size_bytes"]
        )
    message = f"Checkpoint {validated['name']} registrado (versão {version['name']}, {len(manifest)} arquivo(s) no manifesto)."
    activity_repo.log(db, project_id, "checkpoint", message, {"checkpoint_id": checkpoint_id})
    db.commit()
    return get_checkpoint_detail(db, project_id, checkpoint_id)


def get_checkpoint_detail(db, project_id: int, checkpoint_id: int) -> dict:
    require_project(db, project_id)
    checkpoint = checkpoints_repo.get_checkpoint(db, project_id, checkpoint_id)
    if not checkpoint:
        raise NotFoundError("Checkpoint não encontrado neste projeto.")
    checkpoint["files"] = checkpoints_repo.get_checkpoint_files(db, checkpoint_id)
    checkpoint["file_count"] = len(checkpoint["files"])
    checkpoint["hashed_count"] = sum(1 for f in checkpoint["files"] if f.get("sha256"))
    return checkpoint


def list_checkpoints(db, project_id: int) -> list[dict]:
    require_project(db, project_id)
    return checkpoints_repo.list_checkpoints(db, project_id)


def verify_checkpoint(db, project_id: int, checkpoint_id: int) -> dict:
    """Verifica os arquivos atuais contra o manifesto. Não restaura nem altera arquivos."""
    project = require_project(db, project_id)
    checkpoint = get_checkpoint_detail(db, project_id, checkpoint_id)
    folder = project.get("folder_path")
    root = None
    if folder:
        try:
            root = ensure_project_access_folder(project)
        except Exception:
            root = None
    cache: dict[str, str] = {}
    results = []
    counts = {"integro": 0, "alterado": 0, "ausente": 0, "sem_hash": 0, "caminho_invalido": 0, "sem_pasta": 0}
    for entry in checkpoint["files"]:
        outcome = inspect_file_against_hash(root, entry["rel_path"], entry.get("sha256"), cache=cache)
        state = outcome["state"]
        counts[state] = counts.get(state, 0) + 1
        results.append(
            {
                "rel_path": entry["rel_path"],
                "sha256_registrado": entry.get("sha256"),
                "sha256_atual": outcome.get("sha256_atual"),
                "status": state,
                "metodo": outcome.get("metodo"),
            }
        )
    if not results:
        overall = "sem_arquivos"
    elif counts["ausente"] or counts["alterado"] or counts["caminho_invalido"] or counts["sem_pasta"]:
        overall = "falha"
    elif counts["sem_hash"]:
        overall = "parcial"
    else:
        overall = "integro"
    verification = {
        "overall": overall,
        "overall_label": VERIFICATION_LABELS[overall],
        "verified_at": now_iso(),
        "files": results,
        "counts": {key: value for key, value in counts.items() if key in {"integro", "alterado", "ausente", "sem_hash", "caminho_invalido", "sem_pasta"}},
        "scope_note": "Verificação compara o disco atual com o manifesto. Não cria backup e não restaura arquivos.",
    }
    checkpoints_repo.set_verification(db, checkpoint_id, verification)
    activity_repo.log(
        db, project_id, "checkpoint",
        f"Checkpoint {checkpoint['name']} verificado: {verification['overall_label']}.",
        {"checkpoint_id": checkpoint_id},
    )
    db.commit()
    return {"checkpoint": get_checkpoint_detail(db, project_id, checkpoint_id), "verification": verification}
