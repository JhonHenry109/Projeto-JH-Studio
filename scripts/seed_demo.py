"""Carrega o projeto demonstrativo no banco configurado (idempotente).

Uso: .venv\\Scripts\\python.exe scripts/seed_demo.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app import create_app  # noqa: E402
from app.database import get_db  # noqa: E402
from app.errors import AppError  # noqa: E402
from app.services import demo_service  # noqa: E402


def main() -> int:
    app = create_app()
    with app.app_context():
        db = get_db()
        if demo_service.demo_status(db)["loaded"]:
            print("Os dados demonstrativos já estão carregados. Nada foi alterado.")
            return 0
        try:
            result = demo_service.load_demo(db)
        except AppError as exc:
            print("Não foi possível carregar o projeto demonstrativo:", exc.message)
            return 1
    summary = result["summary"]
    print(f"Projeto demonstrativo carregado (id {result['project_id']}): {demo_service.DEMO_NAME}")
    print(
        "Resumo:",
        f"{summary.get('scenes', 0)} cenas,",
        f"{summary.get('versions', 0)} versões,",
        f"{summary.get('checkpoints', 0)} checkpoints,",
        f"{summary.get('renders', 0)} renderizações; validação com",
        f"{summary.get('validation_errors', 0)} erro(s) e {summary.get('validation_warnings', 0)} aviso(s).",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
