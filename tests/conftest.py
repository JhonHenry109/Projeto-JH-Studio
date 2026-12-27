"""Configuração compartilhada dos testes. Todo teste usa banco e pastas temporárias."""
from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from app import create_app
from app.database import get_db
from app.services import project_service


@pytest.fixture
def app(tmp_path):
    database = tmp_path / "instance_test" / "jh_studio_test.sqlite3"
    application = create_app(
        {
            "TESTING": True,
            "DATABASE": str(database),
            "SECRET_KEY": "chave-de-teste-nao-usar-em-producao",
            "FFPROBE_BINARY": os.environ.get("JH_STUDIO_TEST_FFPROBE", "ffprobe"),
            "FFPROBE_TIMEOUT": 10,
            "SCAN_MAX_FILES": 500,
            "SCAN_MAX_DEPTH": 8,
            "HASH_CHUNK_BYTES": 64 * 1024,
            "MAX_SCRIPT_BYTES": 64 * 1024,
        }
    )
    yield application


@pytest.fixture
def db(app):
    with app.app_context():
        yield get_db()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def csrf(client):
    response = client.get("/api/csrf")
    assert response.status_code == 200
    return response.get_json()["csrf_token"]


@pytest.fixture
def api(client, csrf):
    headers = {"X-CSRF-Token": csrf}
    return {"client": client, "headers": headers}


@pytest.fixture
def write_file():
    def _write(folder: Path, rel_path: str, content: bytes | str = b"conteudo") -> Path:
        target = Path(folder) / rel_path
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, str):
            content = content.encode("utf-8")
        target.write_bytes(content)
        return target

    return _write


@pytest.fixture
def project_factory(db, tmp_path):
    counter = {"n": 0}

    def _make(name: str = "Projeto de Teste", folder: Path | None = None, **overrides) -> dict:
        counter["n"] += 1
        if folder is None:
            folder = tmp_path / f"projeto_{counter['n']}"
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        data = {
            "name": name,
            "folder_path": str(folder),
            "description": "Projeto criado em teste automatizado.",
            "objectives": "Validar o funcionamento do JH Studio.",
            "status": "producao",
            "fps": 30,
            "planned_duration_seconds": 120,
        }
        data.update(overrides)
        return project_service.create_project(db, data)

    return _make


def _unused_mode_hint() -> int:
    return stat.S_IFREG
