"""Consultas de retomada. Usa o registro local, sem varrer pastas."""
def context(db, project_id):
    def row(sql):
        data = db.execute(sql, (project_id,)).fetchone()
        return dict(data) if data else None

    return {
        "roteiros": row("SELECT count(*) AS n FROM script_imports WHERE project_id=?")["n"],
        "versoes": row("SELECT count(*) AS n FROM versions WHERE project_id=?")["n"],
        "cena": row("""SELECT id, title, code, updated_at, status FROM scenes
                         WHERE project_id=? ORDER BY updated_at DESC,id DESC LIMIT 1"""),
        "arquivo": row("""SELECT name, modified_at FROM files WHERE project_id=?
                         AND available=1 AND modified_at IS NOT NULL
                         ORDER BY modified_at DESC,id DESC LIMIT 1"""),
        "bloqueios": row("SELECT count(*) AS n FROM scenes WHERE project_id=? AND status='bloqueada'")["n"],
    }
