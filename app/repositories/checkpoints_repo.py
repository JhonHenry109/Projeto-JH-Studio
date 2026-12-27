"""Acesso aos checkpoints e seus manifestos."""
from __future__ import annotations

from ..utils import json_dumps, json_loads, now_iso


def _checkpoint_dict(row, include_snapshots: bool = False) -> dict:
    item = dict(row)
    item["last_verification"] = json_loads(item.pop("last_verification_json"), None)
    if include_snapshots:
        item["scene_snapshot"] = json_loads(item.pop("scene_snapshot_json"), [])
        item["progress"] = json_loads(item.pop("progress_json"), {})
        item["pending"] = json_loads(item.pop("pending_json"), [])
    else:
        item.pop("scene_snapshot_json", None)
        progress = json_loads(item.pop("progress_json", None), {})
        item["progress"] = progress
        pending = json_loads(item.pop("pending_json", None), [])
        item["pending_count"] = len(pending) if isinstance(pending, list) else 0
    return item


def list_checkpoints(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        """
        SELECT c.*, v.name AS version_name,
            (SELECT COUNT(*) FROM checkpoint_files cf WHERE cf.checkpoint_id = c.id) AS file_count,
            (SELECT COUNT(*) FROM checkpoint_files cf WHERE cf.checkpoint_id = c.id AND cf.sha256 IS NOT NULL) AS hashed_count
        FROM checkpoints c JOIN versions v ON v.id = c.version_id
        WHERE c.project_id = ? ORDER BY c.created_at DESC, c.id DESC
        """,
        (project_id,),
    ).fetchall()
    return [_checkpoint_dict(row) for row in rows]


def get_checkpoint(connection, project_id: int, checkpoint_id: int) -> dict | None:
    row = connection.execute(
        """
        SELECT c.*, v.name AS version_name
        FROM checkpoints c JOIN versions v ON v.id = c.version_id
        WHERE c.project_id = ? AND c.id = ?
        """,
        (project_id, checkpoint_id),
    ).fetchone()
    return _checkpoint_dict(row, include_snapshots=True) if row else None


def get_checkpoint_by_name(connection, project_id: int, name: str) -> dict | None:
    row = connection.execute("SELECT * FROM checkpoints WHERE project_id = ? AND name = ?", (project_id, name)).fetchone()
    return dict(row) if row else None


def get_checkpoint_files(connection, checkpoint_id: int) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM checkpoint_files WHERE checkpoint_id = ? ORDER BY rel_path COLLATE NOCASE", (checkpoint_id,)
    ).fetchall()
    return [dict(row) for row in rows]


def create_checkpoint(connection, project_id: int, data: dict) -> int:
    cursor = connection.execute(
        """
        INSERT INTO checkpoints(project_id, version_id, name, notes, scene_snapshot_json, progress_json, pending_json, created_at)
        VALUES(?,?,?,?,?,?,?,?)
        """,
        (
            project_id,
            data["version_id"],
            data["name"],
            data.get("notes", ""),
            json_dumps(data.get("scene_snapshot", [])),
            json_dumps(data.get("progress", {})),
            json_dumps(data.get("pending", [])),
            now_iso(),
        ),
    )
    return int(cursor.lastrowid)


def add_checkpoint_file(connection, checkpoint_id: int, file_id: int | None, rel_path: str, sha256: str | None, size_bytes: int | None) -> None:
    connection.execute(
        "INSERT OR IGNORE INTO checkpoint_files(checkpoint_id, file_id, rel_path, sha256, size_bytes, created_at) VALUES(?,?,?,?,?,?)",
        (checkpoint_id, file_id, rel_path, sha256, size_bytes, now_iso()),
    )


def set_verification(connection, checkpoint_id: int, verification: dict) -> None:
    connection.execute(
        "UPDATE checkpoints SET last_verification_json = ?, last_verified_at = ? WHERE id = ?",
        (json_dumps(verification), now_iso(), checkpoint_id),
    )


def all_checkpoint_files(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        """
        SELECT cf.*, c.name AS checkpoint_name
        FROM checkpoint_files cf JOIN checkpoints c ON c.id = cf.checkpoint_id
        WHERE c.project_id = ? ORDER BY c.id, cf.rel_path
        """,
        (project_id,),
    ).fetchall()
    return [dict(row) for row in rows]
