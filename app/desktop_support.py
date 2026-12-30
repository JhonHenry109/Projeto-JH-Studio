"""Apoio ao iniciador desktop do JH Studio.

Funções pequenas e testáveis usadas pelo launcher empacotado e por run.py:
pasta de dados do usuário, verificação de identidade via /api/health, registro
da instância em execução, verificação de portas e abertura do navegador.
"""
from __future__ import annotations

import json
import logging
import os
import socket
import time
import urllib.error
import urllib.request
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from . import APP_IDENTIFIER

logger = logging.getLogger(__name__)

DEFAULT_PORT = 5000
PORT_RANGE = tuple(range(5000, 5021))
NO_BROWSER_ENV = "JH_STUDIO_NO_BROWSER"
_REGISTRY_NAME = "instancia.json"
class _LoopbackOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _LoopbackOnly())


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def resolve_data_dir(env: dict | None = None) -> Path:
    """Pasta persistente do usuário: %LOCALAPPDATA%\\JHStudio.

    JH_STUDIO_DATA_DIR permite isolar os dados em testes e em usos avançados.
    """
    source = os.environ if env is None else env
    override = (source.get("JH_STUDIO_DATA_DIR") or "").strip()
    if override:
        return Path(override).expanduser()
    local = (source.get("LOCALAPPDATA") or "").strip()
    if local:
        return Path(local) / "JHStudio"
    if os.name == "nt":
        return Path.home() / "AppData" / "Local" / "JHStudio"
    return Path.home() / ".jhstudio"


def ensure_data_layout(root: str | Path) -> dict[str, Path]:
    """Cria (sem apagar nada) as pastas que separam dados, config, logs, demo e temp."""
    base = Path(root)
    base.mkdir(parents=True, exist_ok=True)
    layout = {"root": base}
    for name in ("banco", "config", "logs", "demo", "temp"):
        folder = base / name
        folder.mkdir(parents=True, exist_ok=True)
        layout[name] = folder
    return layout


def health_url(port: int) -> str:
    return f"http://127.0.0.1:{int(port)}/api/health"


def fetch_health(port: int, timeout: float = 1.2) -> dict | None:
    """Lê /api/health em loopback, sem proxy. Retorna None em qualquer falha."""
    try:
        request = urllib.request.Request(
            health_url(port),
            headers={"Accept": "application/json", "User-Agent": "JH-Studio-Launcher"},
            method="GET",
        )
        with _OPENER.open(request, timeout=timeout) as response:
            if getattr(response, "status", 200) != 200:
                return None
            raw = response.read(65536)
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, urllib.error.URLError):
        return None
    return data if isinstance(data, dict) else None


def is_jh_studio_health(data: dict | None) -> bool:
    """Confirma que o serviço na porta é o JH Studio, e não outro programa."""
    if not isinstance(data, dict):
        return False
    return (
        data.get("status") == "ok"
        and data.get("aplicacao") == "JH Studio"
        and data.get("identificador") == APP_IDENTIFIER
    )


def _tcp_open(port: int, timeout: float = 0.2) -> bool:
    """Teste rápido de porta aberta em loopback, sem enviar dados."""
    try:
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def probe_jh_studio(port: int, timeout: float = 1.2) -> bool:
    """Confirma a identidade do JH Studio em uma porta, com teste rápido de porta."""
    if not _tcp_open(port, timeout=min(float(timeout), 0.2)):
        return False
    return is_jh_studio_health(fetch_health(port, timeout=timeout))


def find_jh_studio(ports=PORT_RANGE, timeout: float = 0.6) -> tuple[int, str] | None:
    """Procura uma instância do JH Studio em loopback, confirmando a identidade.

    As sondagens são paralelas e curtas: portas fechadas no Windows podem levar
    o tempo limite de conexão, então a verificação não pode ser sequencial.
    """
    candidates = [int(port) for port in ports]
    if not candidates:
        return None
    workers = min(24, len(candidates))
    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="jh-probe") as executor:
        results = list(executor.map(lambda port: (port, probe_jh_studio(port, timeout=timeout)), candidates))
    for port, ok in results:
        if ok:
            return port, health_url(port).removesuffix("/api/health")
    return None


def registry_path(data_dir: str | Path) -> Path:
    return Path(data_dir) / "config" / _REGISTRY_NAME


def read_registry(data_dir: str | Path) -> dict | None:
    path = registry_path(data_dir)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or type(data.get("port")) is not int or not 0 < data["port"] <= 65535:
        return None
    return data


def write_registry(data_dir: str | Path, port: int, version: str = "") -> dict:
    path = registry_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "port": int(port),
        "url": health_url(port).removesuffix("/api/health"),
        "pid": os.getpid(),
        "versao": version,
        "iniciado_em": utc_now(),
    }
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporary, path)
    return record


def remove_registry(data_dir: str | Path) -> None:
    try:
        registry_path(data_dir).unlink()
    except FileNotFoundError:
        pass
    except OSError:
        logger.debug("Não foi possível remover o registro de instância.", exc_info=True)


def find_existing_url(data_dir: str | Path, ports=PORT_RANGE) -> str | None:
    """Retorna o endereço de uma instância já ativa, somente após confirmar identidade."""
    record = read_registry(data_dir)
    if record:
        port = int(record["port"])
        if port in ports and probe_jh_studio(port, timeout=1.2):
            return health_url(port).removesuffix("/api/health")
    found = find_jh_studio(ports)
    if found:
        return found[1]
    return None


def port_available(port: int, host: str = "127.0.0.1") -> bool:
    """Testa se a porta está livre para um novo servidor local."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "nt" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind((host, int(port)))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def wait_for_jh_studio(port: int, timeout: float = 20.0, interval: float = 0.15) -> bool:
    """Aguarda /api/health confirmar a identidade do JH Studio, com limite de tempo."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if probe_jh_studio(port, timeout=0.8):
            return True
        time.sleep(interval)
    return False


def browser_disabled() -> bool:
    value = (os.environ.get(NO_BROWSER_ENV) or "").strip().lower()
    return value in {"1", "true", "sim", "yes", "on"}


def open_browser(url: str) -> bool:
    """Abre o endereço no navegador padrão do Windows. Nunca lança exceção."""
    try:
        return bool(webbrowser.open(url, new=2))
    except Exception:  # pragma: no cover - proteção de ambiente sem navegador
        logger.exception("Falha ao abrir o navegador padrão.")
        return False


class InstanceLock:
    """Trava por pasta de dados para evitar dois JHS Studio usando o mesmo banco.

    A trava é do sistema operacional (arquivo aberto); se o processo cair, o
    Windows libera o bloqueio automaticamente. O arquivo de trava é ignorado.
    """

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._file = None

    def acquire(self) -> bool:
        if self._file is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        handle = open(self.path, "a+b")
        try:
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:  # pragma: no cover - o JH Studio distribuído é Windows x64
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            return False
        self._file = handle
        return True

    def release(self) -> None:
        handle, self._file = self._file, None
        if handle is None:
            return
        try:
            handle.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:  # pragma: no cover
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            handle.close()
