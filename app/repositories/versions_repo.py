"""Acesso às versões e aos hashes registrados por versão."""
from __future__ import annotations

from ..utils import now_iso


def list_versions(connection, project_id: int) -> list[dict]:
    rows = connection.execute(
        """
        SELECT v.*,
            (SELECT COUNT(*) FROM version_files vf WHERE vf.version_id = v.id) AS file_count,
            (SELECT COUNT(*) FROM version_files vf WHERE vf.version_id = v.id AND vf.sha256 IS NOT NULL) AS hashed_count
        FROM versions v WHERE v.project_id = ? ORDER BY v.version_date DESC, v.id DESC
        """,
        (project_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def get_version(connection, project_id: int, version_id: int) -> dict | None:
    row = connection.execute(
        "SELECT * FROM versions WHERE project_id = ? AND id = ?", (project_id, version_id)
    ).fetchone()
    return dict(row) if row else None


def get_version_by_name(connection, project_id: int, name: str) -> dict | None:
    row = connection.execute("SELECT * FROM versions WHERE project_id = ? AND name = ?", (project_id, name)).fetchone()
    return dict(row) if row else None


def get_version_files(connection, version_id: int) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM version_files WHERE version_id = ? ORDER BY rel_path COLLATE NOCASE", (version_id,)
    ).fetchall()
    return [dict(row) for row in rows]


def create_version(connection, project_id: int, data: dict) -> int:
    now = now_iso()
    cursor = connection.execute(
        """
        INSERT INTO versions(project_id, name, version_date, description, changes, status, notes, created_at, updated_at)
        VALUES(?,?,?,?,?,?,?,?,?)
        """,
        (
            project_id,
            data["name"],
            data["version_date"],
            data.get("description", ""),
            data.get("changes", ""),
            data.get("status", "rascunho"),
            data.get("notes", ""),
            now,
            now,
        ),
    )
    return int(cursor.lastrowid)


def add_version_file(connection, version_id: int, rel_path: str, file_id: int | None, sha256: str | None, size_bytes: int | None) -> None:
    connection.execute(
        "INSERT OR REPLACE INTO version_files(version_id, file_id, rel_path, sha256, size_bytes) VALUES(?,?,?,?,?)",
        (version_id, file_id, rel_path, sha256, size_bytes),
    )


def update_version(connection, project_id: int, version_id: int, data: dict) -> None:
    allowed = {"description", "changes", "status", "notes"}
    fields, values = [], []
    for key in allowed:
        if key in data:
            fields.append(f"{key} = ?")
            values.append(data[key])
    if not fields:
        return
    fields.append("updated_at = ?")
    values.append(now_iso())
    values.extend([project_id, version_id])
    connection.execute(f"UPDATE versions SET {', '.join(fields)} WHERE project_id = ? AND id = ?", values)


def all_version_files(connection, project_id: int) -> list[dict]:
    """Hashes de versões para o motor de validação."""
    rows = connection.execute(
        """
        SELECT vf.*, v.name AS version_name
        FROM version_files vf JOIN versions v ON v.id = vf.version_id
        WHERE v.project_id = ? ORDER BY v.id, vf.rel_path
        """,
        (project_id,),
    ).fetchall()
    return [dict(row) for row in rows]
