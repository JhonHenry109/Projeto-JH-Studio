"""Registro de atividades recentes."""
from __future__ import annotations

from ..utils import json_dumps, json_loads, now_iso


def log(connection, project_id: int | None, kind: str, message: str, metadata: dict | None = None) -> None:
    connection.execute(
        "INSERT INTO activities(project_id, kind, message, metadata_json, created_at) VALUES(?,?,?,?,?)",
        (project_id, kind, message, json_dumps(metadata) if metadata else None, now_iso()),
    )


def recent(connection, limit: int = 10, project_id: int | None = None) -> list[dict]:
    params: list = []
    where = ""
    if project_id is not None:
        where = "WHERE a.project_id = ?"
        params.append(project_id)
    params.append(limit)
    rows = connection.execute(
        f"""
        SELECT a.*, p.name AS project_name
        FROM activities a LEFT JOIN projects p ON p.id = a.project_id
        {where}
        ORDER BY a.created_at DESC, a.id DESC LIMIT ?
        """,
        params,
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["metadata"] = json_loads(item.pop("metadata_json"), {})
        result.append(item)
    return result
