"""Testes das funções do iniciador desktop e do modo de dados do usuário."""
from __future__ import annotations

import json
import socket
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import create_app
from app.database import get_db
from app.desktop_support import (
    ensure_data_layout,
    fetch_health,
    find_existing_url,
    is_jh_studio_health,
    port_available,
    probe_jh_studio,
    read_registry,
    remove_registry,
    resolve_data_dir,
    wait_for_jh_studio,
    write_registry,
)
from app.services import demo_service


class _HealthHandler(BaseHTTPRequestHandler):
    payload: dict | None = None
    status_code = 200
    raw_body: bytes | None = None

    def do_GET(self):  # noqa: N802 - API do http.server
        if self.path != "/api/health":
            self.send_response(404)
            self.end_headers()
            return
        body = self.raw_body if self.raw_body is not None else json.dumps(self.payload).encode("utf-8")
        self.send_response(self.status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


@contextmanager
def _health_server(payload=None, status_code=200, raw_body=None, delay=0.0):
    if delay:
        time.sleep(delay)

    class Handler(_HealthHandler):
        pass

    Handler.payload = payload
    Handler.status_code = status_code
    Handler.raw_body = raw_body
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield int(server.server_address[1])
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def _jh_payload():
    return {"status": "ok", "aplicacao": "JH Studio", "identificador": "jh-studio", "versao": "1.1.0"}


def test_resolve_data_dir_uses_localappdata_and_override(tmp_path):
    env = {"LOCALAPPDATA": str(tmp_path / "LocalAppData")}
    assert resolve_data_dir(env) == tmp_path / "LocalAppData" / "JHStudio"
    override = str(tmp_path / "dados especiais ç")
    assert resolve_data_dir({**env, "JH_STUDIO_DATA_DIR": override}) == tmp_path / "dados especiais ç"


def test_ensure_data_layout_separates_folders(tmp_path):
    root = tmp_path / "JHStudio"
    layout = ensure_data_layout(root)
    for name in ("banco", "config", "logs", "demo", "temp"):
        assert layout[name].is_dir()
        assert layout[name].parent == root


def test_health_identity_accepts_only_jh_studio_and_ignores_proxy():
    with _health_server(_jh_payload()) as port:
        data = fetch_health(port)
        assert data["aplicacao"] == "JH Studio"
        assert is_jh_studio_health(data) is True
        assert probe_jh_studio(port, timeout=1.0) is True
        assert wait_for_jh_studio(port, timeout=3.0, interval=0.05) is True
    with _health_server({"status": "ok", "aplicacao": "Outro Serviço"}) as port:
        data = fetch_health(port)
        assert data is not None
        assert is_jh_studio_health(data) is False
        assert probe_jh_studio(port, timeout=1.0) is False
    with _health_server(raw_body=b"nao e json") as port:
        assert fetch_health(port) is None
        assert probe_jh_studio(port, timeout=1.0) is False


def test_registry_roundtrip_and_existing_instance_only_after_identity(tmp_path):
    data_dir = tmp_path / "JHStudio"
    ensure_data_layout(data_dir)
    assert read_registry(data_dir) is None
    with _health_server(_jh_payload()) as port:
        record = write_registry(data_dir, port, "1.1.0")
        assert record["port"] == port
        assert read_registry(data_dir)["url"] == f"http://127.0.0.1:{port}"
        assert find_existing_url(data_dir, ports=(port,)) == f"http://127.0.0.1:{port}"
        remove_registry(data_dir)
        assert read_registry(data_dir) is None
    # Um registro apontando para um serviço que não é o JH Studio não é reutilizado.
    with _health_server({"status": "ok", "aplicacao": "Outro"}) as port:
        write_registry(data_dir, port, "1.1.0")
        assert find_existing_url(data_dir, ports=(port,)) is None
    remove_registry(data_dir)


def test_port_available_detects_an_occupied_loopback_port():
    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.bind(("127.0.0.1", 0))
    holder.listen(1)
    port = holder.getsockname()[1]
    try:
        assert port_available(port) is False
    finally:
        holder.close()
    assert port_available(port) is True


def test_packaged_data_dir_layout_uses_separate_folders_and_demo_location(tmp_path, monkeypatch):
    data_dir = tmp_path / "LocalAppData" / "JHStudio"
    monkeypatch.setenv("JH_STUDIO_DATA_DIR", str(data_dir))
    monkeypatch.delenv("JH_STUDIO_DATABASE", raising=False)
    monkeypatch.delenv("JH_STUDIO_DEMO_DIR", raising=False)
    app = create_app({"TESTING": True, "FFPROBE_BINARY": "ffprobe-inexistente-jh-studio"})
    assert app.config["DATABASE"] == str(data_dir / "banco" / "jh_studio.sqlite3")
    assert app.config["DEMO_FILES_DIR"] == str(data_dir / "demo" / "projeto_demonstracao")
    assert (data_dir / "banco" / "jh_studio.sqlite3").is_file()
    assert (data_dir / "config" / "secret_key").is_file()
    assert not (data_dir / "instance").exists()
    with app.app_context():
        assert demo_service.demo_root() == data_dir / "demo" / "projeto_demonstracao"
        assert demo_service.demo_status(get_db())["files_available"] is False


def test_health_endpoint_exposes_version_and_identifier(client):
    response = client.get("/api/health")
    data = response.get_json()
    assert data["identificador"] == "jh-studio"
    assert data["versao"] == "1.3.0"
    assert data["versao"] + " · Dados neste computador" in client.get("/").get_data(as_text=True)
    assert data["api"] == 1
