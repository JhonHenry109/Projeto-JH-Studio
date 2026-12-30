"""Executa o Studio em janela própria com serviços locais."""
from __future__ import annotations

import json
import logging
import logging.handlers
import os
import queue
import shutil
import sys
import threading
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not getattr(sys, "frozen", False) and str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from waitress import create_server  # noqa: E402

from app import APP_VERSION, create_app  # noqa: E402
from app.database import get_db  # noqa: E402
from app.desktop_support import (  # noqa: E402
    PORT_RANGE,
    InstanceLock,
    ensure_data_layout,
    find_existing_url,
    port_available,
    probe_jh_studio,
    remove_registry,
    resolve_data_dir,
    utc_now,
    write_registry,
)

LOGGER = logging.getLogger("jh_studio.launcher")
WINDOW_TITLE = "JH Studio"


def resource_path(*parts: str) -> Path:
    """Caminho de um recurso interno (no executável fica dentro de Recursos internos)."""
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = ROOT
    return base.joinpath(*parts)


def configure_logging(logs_dir: Path) -> Path:
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_path = logs_dir / "jh_studio.log"
    handler = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=1024 * 1024, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for existing in list(root.handlers):
        root.removeHandler(existing)
    root.addHandler(handler)
    logging.getLogger("waitress").setLevel(logging.INFO)
    return log_path


def show_native_error(title: str, message: str) -> None:
    """Mostra um erro mesmo quando a janela Tk ainda não existe (exe sem console)."""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(title, message, parent=root)
        root.destroy()
        return
    except Exception:
        pass
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
    except Exception:
        pass


def prepare_demo_assets(data_dir: Path) -> Path:
    """Copia os arquivos fictícios da demonstração para a pasta de dados, sem sobrescrever."""
    source = resource_path("demo", "projeto_demonstracao")
    target = data_dir / "demo" / "projeto_demonstracao"
    target.mkdir(parents=True, exist_ok=True)
    if not source.is_dir():
        LOGGER.warning("Recursos demonstrativos internos não encontrados.")
        return target
    copied = 0
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        destination = target / relative
        if (destination.exists() or path.is_symlink() or destination.is_symlink()
                or destination.resolve() != destination or not destination.is_relative_to(data_dir)):
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("rb") as src, destination.open("xb") as output:
                shutil.copyfileobj(src, output)
            shutil.copystat(path, destination)
        except FileExistsError:
            continue
        copied += 1
    if copied:
        LOGGER.info("Arquivos demonstrativos copiados para a pasta de dados: %s", copied)
    return target


def seed_demo_on_first_run(app, data_dir: Path) -> str:
    """Carrega a demonstração apenas na primeira execução de um banco vazio."""
    marker = data_dir / "config" / "demo_inicial.json"
    if marker.exists():
        return "ignorado"
    result = "falhou"
    with app.app_context():
        db = get_db()
        try:
            count = int(db.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"])
            if count > 0:
                result = "preservado"
            else:
                from app.services import demo_service

                demo_service.load_demo(db)
                result = "carregado"
        except Exception as exc:
            db.rollback()
            LOGGER.warning("A demonstração inicial não foi carregada (%s).", type(exc).__name__)
            return "falhou"
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(
        json.dumps({"resultado": result, "em": utc_now(), "versao": APP_VERSION}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    LOGGER.info("Preparação inicial da demonstração: %s", result)
    return result


class ExistingInstance(Exception):
    def __init__(self, port: int):
        super().__init__(f"JH Studio já está em execução na porta {port}.")
        self.port = int(port)


class ServerController:
    """Controla o servidor Waitress em uma thread e permite encerramento seguro."""

    def __init__(self, app, data_dir: Path, lock: InstanceLock, events: queue.Queue):
        self.app = app
        self.data_dir = data_dir
        self.lock = lock
        self.events = events
        self.stop_event = threading.Event()
        self.done = threading.Event()
        self._state_lock = threading.Lock()
        self.server = None
        self.server_thread: threading.Thread | None = None
        self.port: int | None = None
        self.url: str | None = None
        self.worker_thread = threading.Thread(target=self._run, name="jh-startup", daemon=True)

    def start(self) -> None:
        self.worker_thread.start()

    def _emit(self, kind: str, payload=None) -> None:
        self.events.put((kind, payload))

    def _find_port(self):
        for candidate in PORT_RANGE:
            if self.stop_event.is_set():
                return None, None
            if not port_available(candidate):
                if probe_jh_studio(candidate, timeout=0.8):
                    raise ExistingInstance(candidate)
                LOGGER.info("Porta %s ocupada por outro serviço; tentando a próxima.", candidate)
                continue
            try:
                server = create_server(
                    self.app,
                    host="127.0.0.1",
                    port=int(candidate),
                    threads=4,
                    max_request_body_size=2 * 1024 * 1024,
                    max_request_header_size=32768,
                    connection_limit=32,
                    channel_timeout=60,
                    ident="JHStudio",
                    clear_untrusted_proxy_headers=True,
                )
            except OSError as exc:
                LOGGER.warning("Não foi possível usar a porta %s: %s", candidate, exc)
                continue
            return server, int(server.effective_port)
        raise RuntimeError(
            "Não foi possível encontrar uma porta local livre entre 5000 e 5020. "
            "Feche outros programas que estejam usando essas portas e tente novamente."
        )

    def _wait_ready(self, port: int) -> bool:
        deadline = time.monotonic() + 20.0
        while time.monotonic() < deadline:
            if self.stop_event.is_set():
                return False
            if probe_jh_studio(port, timeout=0.8):
                return True
            if self.server_thread is not None and not self.server_thread.is_alive():
                return False
            time.sleep(0.15)
        return False

    def _run(self) -> None:
        try:
            self._emit("status", "Preparando os dados demonstrativos...")
            prepare_demo_assets(self.data_dir)
            if self.stop_event.is_set():
                return
            self._emit("status", "Preparando o banco de dados...")
            seed_demo_on_first_run(self.app, self.data_dir)
            if self.stop_event.is_set():
                return
            self._emit("status", "Iniciando o servidor local...")
            server, port = self._find_port()
            if server is None:
                return
            with self._state_lock:
                self.server = server
                self.port = port
            thread = threading.Thread(target=server.run, name="jh-waitress", daemon=True)
            with self._state_lock:
                self.server_thread = thread
            thread.start()
            if not self._wait_ready(port):
                if not self.stop_event.is_set():
                    raise RuntimeError(
                        "O servidor local foi iniciado, mas não respondeu em até 20 segundos. "
                        "Feche o aplicativo e tente novamente."
                    )
                return
            url = f"http://127.0.0.1:{port}"
            self.url = url
            write_registry(self.data_dir, port, APP_VERSION)
            LOGGER.info("JH Studio disponível em %s (porta %s).", url, port)
            self._emit("ready", {"url": url, "port": port})
        except ExistingInstance as exc:
            LOGGER.info("Instância existente detectada na porta %s.", exc.port)
            self._emit("existing", {"url": f"http://127.0.0.1:{exc.port}"})
        except Exception as exc:
            LOGGER.error("Falha na inicialização (%s).", type(exc).__name__)
            self._emit("error", str(exc))
        finally:
            self.done.set()

    def close_server(self) -> None:
        with self._state_lock:
            server, thread = self.server, self.server_thread
            self.server = None
        if server is not None:
            try:
                server.close()
            except Exception:
                LOGGER.debug("Falha ao fechar o servidor.", exc_info=True)
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=6)

    def stop(self) -> None:
        self.stop_event.set()
        self.close_server()
        self.app.extensions["job_manager"].stop_cuts()
        self.done.wait(timeout=8)
        self.close_server()


def _reuse_existing(url: str) -> int:
    from app.desktop_window import activate
    LOGGER.info("Instância do JH Studio já ativa em %s.", url)
    activate(WINDOW_TITLE)
    return 0


def _acquire_lock_or_reuse(data_dir: Path, lock: InstanceLock) -> tuple[str, str | None]:
    """Retorna ("locked", None), ("existing", url) ou ("timeout", None)."""
    existing = find_existing_url(data_dir)
    if existing:
        return "existing", existing
    deadline = time.monotonic() + 25.0
    while True:
        if lock.acquire():
            existing = find_existing_url(data_dir)
            if existing:
                lock.release()
                return "existing", existing
            return "locked", None
        existing = find_existing_url(data_dir)
        if existing:
            return "existing", existing
        if time.monotonic() >= deadline:
            return "timeout", None
        time.sleep(0.4)


def main() -> int:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    if os.name == "nt":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("JHStudio.Desktop.1")
        except Exception:
            pass

    data_dir = resolve_data_dir().resolve()
    layout = ensure_data_layout(data_dir)
    import tempfile

    tempfile.tempdir = str(layout["temp"])
    log_path = configure_logging(layout["logs"])
    LOGGER.info(
        "Iniciando JH Studio %s (empacotado=%s).",
        APP_VERSION,
        bool(getattr(sys, "frozen", False)),
    )

    lock = InstanceLock(layout["config"] / "instancia.lock")
    status, existing_url = _acquire_lock_or_reuse(data_dir, lock)
    if status == "existing" and existing_url:
        return _reuse_existing(existing_url)
    if status == "timeout":
        message = (
            "Outra janela do JH Studio parece estar aberta, mas não respondeu em 25 segundos.\n\n"
            "Aguarde alguns instantes e tente novamente. Se o problema continuar, reinicie o computador "
            f"ou consulte o log em:\n{log_path}"
        )
        LOGGER.error("Tempo esgotado aguardando a instância existente.")
        show_native_error(WINDOW_TITLE, message)
        return 1

    try:
        os.environ["JH_STUDIO_DATA_DIR"] = str(data_dir)
        if getattr(sys, "frozen", False):
            for key in ("JH_STUDIO_DATABASE", "JH_STUDIO_DEMO_DIR", "JH_STUDIO_FFPROBE"):
                os.environ.pop(key, None)
        app = create_app()
    except Exception as exc:
        LOGGER.error("Falha ao preparar a aplicação (%s).", type(exc).__name__)
        lock.release()
        show_native_error(
            WINDOW_TITLE,
            "Não foi possível preparar o banco de dados do JH Studio.\n\n"
            f"Verifique se a pasta {data_dir} pode ser gravada e consulte o log:\n{log_path}",
        )
        return 1

    from app.desktop_window import show
    events = queue.Queue()
    controller = ServerController(app, data_dir, lock, events)
    controller.start()
    try:
        while True:
            kind, payload = events.get(timeout=90)
            if kind == "existing":
                return _reuse_existing(payload["url"])
            if kind == "error":
                raise RuntimeError(payload)
            if kind == "ready":
                show(WINDOW_TITLE, payload["url"], controller.stop_event, "#111116")
                return 0
    except Exception:
        LOGGER.error("Falha ao abrir a janela.")
        show_native_error(WINDOW_TITLE, "Não foi possível abrir o Studio. Confira o Microsoft Edge WebView2 e o log do aplicativo.")
        return 1
    finally:
        controller.stop()
        if controller.url:
            remove_registry(data_dir)
        lock.release()


if __name__ == "__main__":
    raise SystemExit(main())
