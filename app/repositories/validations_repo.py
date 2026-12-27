"""Acesso às execuções do motor de validação."""
from __future__ import annotations

from ..utils import json_dumps, json_loads


def _issue_dict(row) -> dict:
    return dict(row)


def create_validation(connection, project_id: int, ran_at: str, status: str, summary: dict, checks: list[dict], issues: list[dict]) -> int:
    cursor = connection.execute(
        "INSERT INTO validations(project_id, ran_at, status, summary_json, checks_json) VALUES(?,?,?,?,?)",
        (project_id, ran_at, status, json_dumps(summary), json_dumps(checks)),
    )
    validation_id = int(cursor.lastrowid)
    for issue in issues:
        connection.execute(
            """
            INSERT INTO validation_issues(validation_id, rule_code, category, severity, title, description,
                                          evidence, entity_type, entity_id, entity_label, suggested_action)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                validation_id,
                issue["rule_code"],
                issue["category"],
                issue["severity"],
                issue["title"],
                issue["description"],
                issue.get("evidence", ""),
                issue.get("entity_type", ""),
                issue.get("entity_id"),
                issue.get("entity_label", ""),
                issue.get("suggested_action", ""),
            ),
        )
    return validation_id


def _validation_dict(row, include_detail: bool = False) -> dict:
    item = dict(row)
    item["summary"] = json_loads(item.pop("summary_json"), {})
    checks = json_loads(item.pop("checks_json", None), [])
    if include_detail:
        item["checks"] = checks
    else:
        item["checks_total"] = len(checks) if isinstance(checks, list) else 0
    return item


def get_validation(connection, project_id: int, validation_id: int) -> dict | None:
    row = connection.execute(
        "SELECT * FROM validations WHERE project_id = ? AND id = ?", (project_id, validation_id)
    ).fetchone()
    if not row:
        return None
    item = _validation_dict(row, include_detail=True)
    issues = connection.execute(
        "SELECT * FROM validation_issues WHERE validation_id = ? ORDER BY CASE severity WHEN 'erro' THEN 0 ELSE 1 END, id",
        (validation_id,),
    ).fetchall()
    item["issues"] = [_issue_dict(issue) for issue in issues]
    return item


def latest_validation(connection, project_id: int) -> dict | None:
    row = connection.execute(
        "SELECT id FROM validations WHERE project_id = ? ORDER BY ran_at DESC, id DESC LIMIT 1", (project_id,)
    ).fetchone()
    return get_validation(connection, project_id, int(row["id"])) if row else None


def list_validations(connection, project_id: int, limit: int = 20) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM validations WHERE project_id = ? ORDER BY ran_at DESC, id DESC LIMIT ?", (project_id, limit)
    ).fetchall()
    return [_validation_dict(row) for row in rows]


def issues_for_validation(connection, validation_id: int) -> list[dict]:
    rows = connection.execute(
        "SELECT * FROM validation_issues WHERE validation_id = ? ORDER BY CASE severity WHEN 'erro' THEN 0 ELSE 1 END, id",
        (validation_id,),
    ).fetchall()
    return [dict(row) for row in rows]
