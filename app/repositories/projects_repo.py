"""Acesso aos projetos."""
from __future__ import annotations

from ..utils import now_iso

PROJECT_LIST_SQL = """
SELECT p.*,
    (SELECT COUNT(*) FROM scenes s WHERE s.project_id = p.id) AS scene_count,
    (SELECT COUNT(*) FROM scenes s WHERE s.project_id = p.id AND s.status = 'concluida') AS done_scene_count,
    (SELECT COUNT(*) FROM files f WHERE f.project_id = p.id AND f.available = 1) AS file_count,
    (SELECT COUNT(*) FROM files f WHERE f.project_id = p.id) AS file_count_total,
    (SELECT v.name FROM versions v WHERE v.project_id = p.id ORDER BY v.version_date DESC, v.id DESC LIMIT 1) AS latest_version,
    (SELECT c.name FROM checkpoints c WHERE c.project_id = p.id ORDER BY c.created_at DESC, c.id DESC LIMIT 1) AS latest_checkpoint,
    (SELECT va.status FROM validations va WHERE va.project_id = p.id ORDER BY va.ran_at DESC, va.id DESC LIMIT 1) AS last_validation_status
FROM projects p
"""


def list_projects(connection, include_archived: bool = False) -> list[dict]:
    where = "" if include_archived else "WHERE p.archived_at IS NULL"
    rows = connection.execute(
        f"{PROJECT_LIST_SQL} {where} ORDER BY (p.archived_at IS NOT NULL), p.updated_at DESC, p.id DESC"
    ).fetchall()
    return [dict(row) for row in rows]


def get_project(connection, project_id: int) -> dict | None:
    row = connection.execute(f"{PROJECT_LIST_SQL} WHERE p.id = ?", (project_id,)).fetchone()
    return dict(row) if row else None


def get_project_raw(connection, project_id: int) -> dict | None:
    row = connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return dict(row) if row else None


def find_by_demo_key(connection, demo_key: str) -> dict | None:
    row = connection.execute("SELECT * FROM projects WHERE demo_key = ?", (demo_key,)).fetchone()
    return dict(row) if row else None


def create_project(connection, data: dict, demo_key: str | None = None) -> int:
    now = now_iso()
    cursor = connection.execute(
        """
        INSERT INTO projects(name, folder_path, description, objectives, status, fps,
                             planned_duration_seconds, demo_key, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?)
        """,
        (
            data["name"],
            data.get("folder_path"),
            data.get("description", ""),
            data.get("objectives", ""),
            data.get("status", "planejamento"),
            data.get("fps"),
            data.get("planned_duration_seconds"),
            demo_key,
            now,
            now,
        ),
    )
    return int(cursor.lastrowid)


def update_project(connection, project_id: int, data: dict) -> None:
    if not data:
        return
    allowed = {"name", "folder_path", "description", "objectives", "status", "fps", "planned_duration_seconds"}
    fields = []
    values = []
    for key in allowed:
        if key in data:
            fields.append(f"{key} = ?")
            values.append(data[key])
    if not fields:
        return
    fields.append("updated_at = ?")
    values.append(now_iso())
    values.append(project_id)
    connection.execute(f"UPDATE projects SET {', '.join(fields)} WHERE id = ?", values)


def set_archived(connection, project_id: int, archived: bool) -> None:
    now = now_iso()
    if archived:
        connection.execute("UPDATE projects SET archived_at = ?, updated_at = ? WHERE id = ?", (now, now, project_id))
    else:
        connection.execute("UPDATE projects SET archived_at = NULL, updated_at = ? WHERE id = ?", (now, project_id))


def delete_project(connection, project_id: int) -> None:
    connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
