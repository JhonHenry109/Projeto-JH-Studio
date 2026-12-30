"""Indicadores do dashboard calculados exclusivamente a partir do banco."""
from __future__ import annotations

from ..models import CATEGORY_LABELS, SCENE_STATUS_LABELS, SCENE_STATUSES
from ..repositories import (
    activity_repo,
    overview,
    checkpoints_repo,
    files_repo,
    projects_repo,
    renders_repo,
    validations_repo,
    versions_repo,
)
from .project_service import get_project_detail


def get_dashboard(db, active_project_id: int | None = None) -> dict:
    all_projects = projects_repo.list_projects(db, include_archived=True)
    active_projects = [project for project in all_projects if not project.get("archived_at")]
    archived_count = len(all_projects) - len(active_projects)

    selected = None
    if active_project_id is not None:
        selected = next((project for project in active_projects if int(project["id"]) == int(active_project_id)), None)
    if selected is None and active_projects:
        selected = active_projects[0]

    result = {
        "totais": {
            "projetos_ativos": len(active_projects),
            "projetos_arquivados": archived_count,
            "projetos_total": len(all_projects),
        },
        "projeto_ativo": None,
        "indicadores": {},
        "cenas_por_estado": [],
        "arquivos_por_categoria": [],
        "atividades": activity_repo.recent(db, limit=10, project_id=None if selected is None else int(selected["id"])),
    }
    if selected is None:
        result["indicadores"] = {
            "alertas": {"status": "nao_verificado", "status_label": "Não verificado", "errors": 0, "warnings": 0, "issues": []},
        }
        return result

    project_id = int(selected["id"])
    project = get_project_detail(db, project_id)
    progress = project["progress"]
    files_raw = files_repo.all_files_raw(db, project_id)
    available_files = [file for file in files_raw if file["available"]]
    versions = versions_repo.list_versions(db, project_id)
    checkpoints = checkpoints_repo.list_checkpoints(db, project_id)
    latest_validation = validations_repo.latest_validation(db, project_id)
    renders_by_status = renders_repo.status_counts(db, project_id)

    if latest_validation:
        summary = latest_validation["summary"]
        alerts = {
            "id": int(latest_validation["id"]),
            "ran_at": latest_validation["ran_at"],
            "status": latest_validation["status"],
            "status_label": summary.get("status_label"),
            "errors": summary.get("errors", 0),
            "warnings": summary.get("warnings", 0),
            "checks_verified": summary.get("checks_verified", 0),
            "checks_total": summary.get("checks_total", 0),
            "issues": latest_validation["issues"][:6],
            "issues_total": len(latest_validation["issues"]),
        }
    else:
        alerts = {
            "id": None,
            "ran_at": None,
            "status": "nao_verificado",
            "status_label": "Não verificado",
            "errors": 0,
            "warnings": 0,
            "checks_verified": 0,
            "checks_total": 0,
            "issues": [],
            "issues_total": 0,
        }

    last_version = versions[0] if versions else None
    last_checkpoint = checkpoints[0] if checkpoints else None
    category_counts = files_repo.category_counts(db, project_id)

    result["retomada"] = overview.context(db, project_id)
    result["projeto_ativo"] = {
        "id": project["id"],
        "nome": project["name"],
        "estado": project["status"],
        "estado_label": project["status_label"],
        "fps": project["fps"],
        "duracao_planejada_segundos": project["planned_duration_seconds"],
        "demonstracao": bool(project.get("demo_key")),
        "descricao": project["description"],
    }
    result["indicadores"] = {
        "cenas_total": progress["total_scenes"],
        "cenas_concluidas": progress["completed_scenes"],
        "progresso_cenas_percent": progress["percent_by_scenes"],
        "progresso_temporal_percent": progress["temporal_percent"],
        "tempo_coberto_segundos": progress["covered_seconds"],
        "arquivos_inventariados": len(available_files),
        "arquivos_registros": len(files_raw),
        "arquivos_com_hash": sum(1 for file in files_raw if file.get("sha256")),
        "armazenamento_bytes": files_repo.storage_bytes(db, project_id),
        "ultima_versao": None
        if not last_version
        else {
            "id": int(last_version["id"]),
            "nome": last_version["name"],
            "data": last_version["version_date"],
            "status": last_version["status"],
            "file_count": int(last_version["file_count"]),
        },
        "ultimo_checkpoint": None
        if not last_checkpoint
        else {
            "id": int(last_checkpoint["id"]),
            "nome": last_checkpoint["name"],
            "criado_em": last_checkpoint["created_at"],
            "versao": last_checkpoint["version_name"],
            "file_count": int(last_checkpoint["file_count"]),
            "hashed_count": int(last_checkpoint["hashed_count"]),
        },
        "renderizacoes": {"total": sum(renders_by_status.values()), "por_estado": renders_by_status},
        "alertas": alerts,
    }
    result["cenas_por_estado"] = [
        {"status": status, "label": SCENE_STATUS_LABELS[status], "total": progress["status_counts"].get(status, 0)}
        for status in SCENE_STATUSES
    ]
    result["arquivos_por_categoria"] = [
        {"categoria": category, "label": CATEGORY_LABELS.get(category, category), "total": total}
        for category, total in sorted(category_counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return result
