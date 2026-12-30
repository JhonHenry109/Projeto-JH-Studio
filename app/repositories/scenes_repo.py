"""Acesso às cenas e às associações cena-arquivo."""
from __future__ import annotations

from ..utils import now_iso

SORT_FIELDS = {
    "code": "s.code COLLATE NOCASE",
    "title": "s.title COLLATE NOCASE",
    "chapter": "s.chapter COLLATE NOCASE",
    "start": "s.start_seconds",
    "end": "s.end_seconds",
    "status": "s.status",
    "updated": "s.updated_at",
}
SCENE_SELECT = """
SELECT s.*,
    (s.end_seconds - s.start_seconds) AS duration_seconds,
    (SELECT COUNT(*) FROM scene_files sf WHERE sf.scene_id = s.id) AS file_count
FROM scenes s
"""


def _scene_dict(row) -> dict:
    item = dict(row)
    item["duration_seconds"] = round(item["end_seconds"] - item["start_seconds"], 3)
    return item


def list_scenes(
    connection,
    project_id: int,
    *,
    status: str | None = None,
    chapter: str | None = None,
    query: str | None = None,
    sort: str = "start",
    order: str = "asc",
) -> list[dict]:
    where = ["s.project_id = ?"]
    params: list = [project_id]
    if status:
        where.append("s.status = ?")
        params.append(status)
    if chapter:
        where.append("s.chapter = ?")
        params.append(chapter)
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        where.append(
            "(s.code LIKE ? ESCAPE '\\' OR s.title LIKE ? ESCAPE '\\' OR s.description LIKE ? ESCAPE '\\' "
            "OR s.narrative_excerpt LIKE ? ESCAPE '\\')"
        )
        pattern = f"%{escaped}%"
        params.extend([pattern, pattern, pattern, pattern])
    sort_sql = SORT_FIELDS.get(sort, SORT_FIELDS["start"])
    direction = "DESC" if str(order).lower() == "desc" else "ASC"
    rows = connection.execute(
        f"{SCENE_SELECT} WHERE {' AND '.join(where)} ORDER BY {sort_sql} {direction}, s.id ASC",
        params,
    ).fetchall()
    return [_scene_dict(row) for row in rows]


def all_scenes(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        f"{SCENE_SELECT} WHERE s.project_id = ? ORDER BY s.chapter COLLATE NOCASE, s.start_seconds, s.id",
        (project_id,),
    ).fetchall()
    return [_scene_dict(row) for row in rows]


def get_scene(connection, project_id: int, scene_id: int) -> dict | None:
    row = connection.execute(
        f"{SCENE_SELECT} WHERE s.project_id = ? AND s.id = ?", (project_id, scene_id)
    ).fetchone()
    return _scene_dict(row) if row else None


def get_scene_files(connection, scene_id: int) -> list[dict]:
    rows = connection.execute(
        """
        SELECT f.* FROM scene_files sf JOIN files f ON f.id = sf.file_id
        WHERE sf.scene_id = ? ORDER BY f.rel_path COLLATE NOCASE
        """,
        (scene_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_file_ids_for_scene(connection, scene_id: int) -> list[int]:
    rows = connection.execute("SELECT file_id FROM scene_files WHERE scene_id = ?", (scene_id,)).fetchall()
    return [int(row["file_id"]) for row in rows]


def create_scene(connection, project_id: int, data: dict) -> int:
    now = now_iso()
    cursor = connection.execute(
        """
        INSERT INTO scenes(project_id, code, title, description, chapter, start_seconds, end_seconds,
                           technique, narrative_excerpt, status, notes, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            project_id,
            data["code"],
            data["title"],
            data.get("description", ""),
            data.get("chapter") or "Sem capítulo",
            data["start_seconds"],
            data["end_seconds"],
            data.get("technique", ""),
            data.get("narrative_excerpt", ""),
            data.get("status", "planejada"),
            data.get("notes", ""),
            now,
            now,
        ),
    )
    return int(cursor.lastrowid)


def update_scene(connection, project_id: int, scene_id: int, data: dict) -> None:
    allowed = {
        "code", "title", "description", "chapter", "start_seconds", "end_seconds",
        "technique", "narrative_excerpt", "status", "notes",
    }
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
    values.extend([project_id, scene_id])
    connection.execute(f"UPDATE scenes SET {', '.join(fields)} WHERE project_id = ? AND id = ?", values)


def delete_scene(connection, project_id: int, scene_id: int) -> None:
    connection.execute("DELETE FROM scenes WHERE project_id = ? AND id = ?", (project_id, scene_id))


def attach_cut(connection, scene_id: int, file_id: int) -> None:
    now = now_iso()
    connection.execute("INSERT INTO scene_files(scene_id, file_id, created_at) VALUES(?,?,?)",
                       (scene_id, file_id, now))
    connection.execute("UPDATE scenes SET updated_at = ? WHERE id = ?", (now, scene_id))


def set_scene_files(connection, scene_id: int, file_ids: list[int]) -> None:
    connection.execute("DELETE FROM scene_files WHERE scene_id = ?", (scene_id,))
    now = now_iso()
    for file_id in file_ids:
        connection.execute(
            "INSERT OR IGNORE INTO scene_files(scene_id, file_id, created_at) VALUES(?,?,?)",
            (scene_id, file_id, now),
        )


def status_counts(connection, project_id: int) -> dict[str, int]:
    rows = connection.execute(
        "SELECT status, COUNT(*) AS total FROM scenes WHERE project_id = ? GROUP BY status", (project_id,)
    ).fetchall()
    return {row["status"]: int(row["total"]) for row in rows}
