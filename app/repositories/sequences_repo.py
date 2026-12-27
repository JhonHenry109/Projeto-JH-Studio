"""Sequências (capítulos) e configuração de cobertura contínua."""
from __future__ import annotations

from ..utils import now_iso


def list_sequences(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        """
        SELECT q.*,
            (SELECT COUNT(*) FROM scenes s WHERE s.project_id = q.project_id AND s.chapter = q.name) AS scene_count
        FROM sequences q WHERE q.project_id = ? ORDER BY q.name COLLATE NOCASE
        """,
        (project_id,),
    ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["continuous"] = bool(item["continuous"])
        item["allow_overlaps"] = bool(item["allow_overlaps"])
        result.append(item)
    return result


def ensure_sequence(connection, project_id: int, name: str) -> None:
    connection.execute(
        "INSERT OR IGNORE INTO sequences(project_id, name, continuous, allow_overlaps, created_at) VALUES(?,?,0,0,?)",
        (project_id, name, now_iso()),
    )


def update_settings(connection, project_id: int, items: list[dict]) -> None:
    for item in items:
        connection.execute(
            "UPDATE sequences SET continuous = ?, allow_overlaps = ? WHERE project_id = ? AND name = ?",
            (1 if item["continuous"] else 0, 1 if item["allow_overlaps"] else 0, project_id, item["name"]),
        )
