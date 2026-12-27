"""Acesso aos roteiros e legendas importados como referência."""
from __future__ import annotations

from ..utils import json_dumps, json_loads, now_iso


def _script_dict(row, include_content: bool = False) -> dict:
    item = dict(row)
    item["blocks"] = json_loads(item.pop("blocks_json"), [])
    if not include_content:
        item.pop("content", None)
    return item


def create_import(connection, project_id: int, filename: str, kind: str, size_bytes: int, content: str, blocks: list[dict]) -> int:
    cursor = connection.execute(
        "INSERT INTO script_imports(project_id, filename, kind, size_bytes, content, blocks_json, created_at) VALUES(?,?,?,?,?,?,?)",
        (project_id, filename, kind, size_bytes, content, json_dumps(blocks), now_iso()),
    )
    return int(cursor.lastrowid)


def list_imports(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM script_imports WHERE project_id = ? ORDER BY created_at DESC, id DESC", (project_id,)
    ).fetchall()
    return [_script_dict(row) for row in rows]


def get_import(connection, project_id: int, import_id: int) -> dict | None:
    row = connection.execute(
        "SELECT * FROM script_imports WHERE project_id = ? AND id = ?", (project_id, import_id)
    ).fetchone()
    return _script_dict(row, include_content=True) if row else None


def delete_import(connection, project_id: int, import_id: int) -> None:
    connection.execute("DELETE FROM script_imports WHERE project_id = ? AND id = ?", (project_id, import_id))
