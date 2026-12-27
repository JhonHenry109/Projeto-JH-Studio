"""Acesso aos arquivos inventariados."""
from __future__ import annotations

from ..utils import now_iso


def _file_dict(row) -> dict:
    item = dict(row)
    item["available"] = bool(item["available"])
    if item["has_audio"] is not None:
        item["has_audio"] = bool(item["has_audio"])
    return item


def list_files(
    connection,
    project_id: int,
    *,
    category: str | None = None,
    query: str | None = None,
    availability: str | None = None,
) -> list[dict]:
    where = ["project_id = ?"]
    params: list = [project_id]
    if category:
        where.append("category = ?")
        params.append(category)
    if availability == "available":
        where.append("available = 1")
    elif availability == "missing":
        where.append("available = 0")
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        where.append("(rel_path LIKE ? ESCAPE '\\' OR name LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern])
    rows = connection.execute(
        f"SELECT * FROM files WHERE {' AND '.join(where)} ORDER BY rel_path COLLATE NOCASE, id",
        params,
    ).fetchall()
    return [_file_dict(row) for row in rows]


def all_files_raw(connection, project_id: int) -> list[dict]:
    rows = connection.execute("SELECT * FROM files WHERE project_id = ? ORDER BY rel_path", (project_id,)).fetchall()
    return [dict(row) for row in rows]


def get_file(connection, project_id: int, file_id: int) -> dict | None:
    row = connection.execute("SELECT * FROM files WHERE project_id = ? AND id = ?", (project_id, file_id)).fetchone()
    return _file_dict(row) if row else None


def get_file_by_rel(connection, project_id: int, rel_path: str) -> dict | None:
    row = connection.execute(
        "SELECT * FROM files WHERE project_id = ? AND rel_path = ?", (project_id, rel_path)
    ).fetchone()
    return _file_dict(row) if row else None


def get_files_by_ids(connection, project_id: int, file_ids: list[int]) -> list[dict]:
    if not file_ids:
        return []
    placeholders = ",".join("?" for _ in file_ids)
    rows = connection.execute(
        f"SELECT * FROM files WHERE project_id = ? AND id IN ({placeholders}) ORDER BY rel_path COLLATE NOCASE",
        [project_id, *file_ids],
    ).fetchall()
    return [_file_dict(row) for row in rows]


def insert_inventory_file(connection, project_id: int, meta: dict) -> int:
    now = now_iso()
    cursor = connection.execute(
        """
        INSERT INTO files(project_id, rel_path, name, extension, category, size_bytes, modified_at, available,
                          duration_seconds, width, height, fps, video_codec, audio_codec, has_audio,
                          media_checked_at, first_seen_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            project_id,
            meta["rel_path"],
            meta["name"],
            meta["extension"],
            meta["category"],
            meta["size_bytes"],
            meta.get("modified_at"),
            1 if meta.get("available", True) else 0,
            meta.get("duration_seconds"),
            meta.get("width"),
            meta.get("height"),
            meta.get("fps"),
            meta.get("video_codec"),
            meta.get("audio_codec"),
            None if meta.get("has_audio") is None else (1 if meta["has_audio"] else 0),
            meta.get("media_checked_at"),
            now,
            now,
        ),
    )
    return int(cursor.lastrowid)


def update_inventory_file(connection, file_id: int, meta: dict) -> None:
    connection.execute(
        """
        UPDATE files SET name = ?, extension = ?, category = ?, size_bytes = ?, modified_at = ?, available = ?,
            duration_seconds = ?, width = ?, height = ?, fps = ?, video_codec = ?, audio_codec = ?,
            has_audio = ?, media_checked_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            meta["name"],
            meta["extension"],
            meta["category"],
            meta["size_bytes"],
            meta.get("modified_at"),
            1 if meta.get("available", True) else 0,
            meta.get("duration_seconds"),
            meta.get("width"),
            meta.get("height"),
            meta.get("fps"),
            meta.get("video_codec"),
            meta.get("audio_codec"),
            None if meta.get("has_audio") is None else (1 if meta["has_audio"] else 0),
            meta.get("media_checked_at"),
            now_iso(),
            file_id,
        ),
    )


def set_available(connection, file_id: int, available: bool) -> None:
    connection.execute(
        "UPDATE files SET available = ?, updated_at = ? WHERE id = ?",
        (1 if available else 0, now_iso(), file_id),
    )


def update_hash(connection, file_id: int, sha256: str, size_bytes: int, mtime: float, recorded_at: str) -> None:
    connection.execute(
        """
        UPDATE files SET sha256 = ?, hash_size_bytes = ?, hash_mtime = ?, hash_recorded_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (sha256, size_bytes, mtime, recorded_at, now_iso(), file_id),
    )


def update_media(connection, file_id: int, media: dict | None, checked_at: str) -> None:
    media = media or {}
    connection.execute(
        """
        UPDATE files SET duration_seconds = ?, width = ?, height = ?, fps = ?, video_codec = ?, audio_codec = ?,
            has_audio = ?, media_checked_at = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            media.get("duration_seconds"),
            media.get("width"),
            media.get("height"),
            media.get("fps"),
            media.get("video_codec"),
            media.get("audio_codec"),
            None if media.get("has_audio") is None else (1 if media["has_audio"] else 0),
            checked_at,
            now_iso(),
            file_id,
        ),
    )


def category_counts(connection, project_id: int) -> dict[str, int]:
    rows = connection.execute(
        "SELECT category, COUNT(*) AS total FROM files WHERE project_id = ? AND available = 1 GROUP BY category",
        (project_id,),
    ).fetchall()
    return {row["category"]: int(row["total"]) for row in rows}


def storage_bytes(connection, project_id: int) -> int:
    row = connection.execute(
        "SELECT COALESCE(SUM(size_bytes), 0) AS total FROM files WHERE project_id = ? AND available = 1",
        (project_id,),
    ).fetchone()
    return int(row["total"])
