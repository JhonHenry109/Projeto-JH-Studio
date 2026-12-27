"""Inicializa o banco SQLite local do JH Studio (idempotente).

Uso: .venv\\Scripts\\python.exe scripts/init_db.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.database import get_db  # noqa: E402


def main() -> int:
    app = create_app()
    with app.app_context():
        db = get_db()
        version = db.execute("SELECT MAX(version) AS v FROM schema_migrations").fetchone()["v"]
        projects = db.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"]
    print("Banco inicializado:", app.config["DATABASE"])
    print(f"Versão do esquema: {version}")
    print(f"Projetos cadastrados: {projects}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
