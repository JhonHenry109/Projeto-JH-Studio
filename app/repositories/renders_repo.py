"""Acesso aos registros de renderização."""
from __future__ import annotations

from ..utils import json_dumps, json_loads, now_iso

RENDER_SELECT = """
SELECT r.*, s.code AS scene_code, s.title AS scene_title
FROM renders r LEFT JOIN scenes s ON s.id = r.scene_id
"""


def _render_dict(row) -> dict:
    item = dict(row)
    item["inspection"] = json_loads(item.pop("inspection_json"), None)
    return item


def list_renders(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        f"{RENDER_SELECT} WHERE r.project_id = ? ORDER BY r.created_at DESC, r.id DESC", (project_id,)
    ).fetchall()
    return [_render_dict(row) for row in rows]


def get_render(connection, project_id: int, render_id: int) -> dict | None:
    row = connection.execute(
        f"{RENDER_SELECT} WHERE r.project_id = ? AND r.id = ?", (project_id, render_id)
    ).fetchone()
    return _render_dict(row) if row else None


def create_render(connection, project_id: int, data: dict) -> int:
    now = now_iso()
    cursor = connection.execute(
        """
        INSERT INTO renders(project_id, scene_id, output_rel_path, tool, started_at, finished_at, status,
                            reported_duration_seconds, notes, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            project_id,
            data.get("scene_id"),
            data.get("output_rel_path", ""),
            data.get("tool", ""),
            data.get("started_at"),
            data.get("finished_at"),
            data.get("status", "planejada"),
            data.get("reported_duration_seconds"),
            data.get("notes", ""),
            now,
            now,
        ),
    )
    return int(cursor.lastrowid)


def update_render(connection, project_id: int, render_id: int, data: dict) -> None:
    allowed = {
        "scene_id", "output_rel_path", "tool", "started_at", "finished_at", "status",
        "reported_duration_seconds", "notes",
    }
    fields, values = [], []
    for key in allowed:
        if key in data:
            fields.append(f"{key} = ?")
            values.append(data[key])
    if not fields:
        return
    fields.append("updated_at = ?")
    values.append(now_iso())
    values.extend([project_id, render_id])
    connection.execute(f"UPDATE renders SET {', '.join(fields)} WHERE project_id = ? AND id = ?", values)


def set_inspection(connection, project_id: int, render_id: int, status: str, inspection: dict | None, inspected_at: str) -> None:
    connection.execute(
        "UPDATE renders SET inspection_status = ?, inspection_json = ?, inspected_at = ?, updated_at = ? WHERE project_id = ? AND id = ?",
        (status, json_dumps(inspection) if inspection is not None else None, inspected_at, now_iso(), project_id, render_id),
    )


def delete_render(connection, project_id: int, render_id: int) -> None:
    connection.execute("DELETE FROM renders WHERE project_id = ? AND id = ?", (project_id, render_id))


def status_counts(connection, project_id: int) -> dict[str, int]:
    rows = connection.execute(
        "SELECT status, COUNT(*) AS total FROM renders WHERE project_id = ? GROUP BY status", (project_id,)
    ).fetchall()
    return {row["status"]: int(row["total"]) for row in rows}
