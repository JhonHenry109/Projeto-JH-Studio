"""Iniciador desktop do JH Studio (usado pelo executável empacotado).

Fluxo: localiza recursos internos, prepara a pasta de dados do usuário, cria ou
migra o banco, carrega a demonstração na primeira execução, inicia o servidor
local com Waitress em 127.0.0.1, confirma /api/health, abre o navegador padrão
e mantém uma janela de controle com "Abrir aplicativo" e "Encerrar aplicativo".
"""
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
    browser_disabled,
    ensure_data_layout,
    find_existing_url,
    open_browser,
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
        LOGGER.warning("Recursos demonstrativos internos não encontrados: %s", source)
        return target
    copied = 0
    for path in sorted(source.rglob("*")):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        destination = target / relative
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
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
            LOGGER.warning("A demonstração inicial não foi carregada: %s", exc)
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
            browser_state = "disabled"
            if browser_disabled():
                LOGGER.info("Abertura automática do navegador desativada por %s.", "JH_STUDIO_NO_BROWSER")
            else:
                opened = open_browser(url)
                LOGGER.info("Abertura do navegador padrão solicitada: %s.", "ok" if opened else "falhou")
                browser_state = "ok" if opened else "failed"
            self._emit("ready", {"url": url, "port": port, "browser": browser_state})
        except ExistingInstance as exc:
            LOGGER.info("Instância existente detectada na porta %s.", exc.port)
            self._emit("existing", {"url": f"http://127.0.0.1:{exc.port}"})
        except Exception as exc:
            LOGGER.error("Falha na inicialização: %s\n%s", exc, traceback.format_exc())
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
        self.done.wait(timeout=8)
        self.close_server()


class ControlWindow:
    """Janela Tk leve com estado, botão Abrir aplicativo e botão Encerrar aplicativo."""

    BG = "#0f141a"
    PANEL = "#161b22"
    TEXT = "#e6edf3"
    MUTED = "#8b949e"
    ACCENT = "#5b8def"
    ACCENT_ACTIVE = "#7aa5f5"
    DANGER = "#f85149"
    OK = "#3fb950"

    def __init__(self, root, app, data_dir: Path, lock: InstanceLock, events: queue.Queue, log_path: Path):
        import tkinter as tk

        self.tk = tk
        self.root = root
        self.data_dir = data_dir
        self.lock = lock
        self.events = events
        self.log_path = log_path
        self.controller = ServerController(app, data_dir, lock, events)
        self.url: str | None = None
        self._closing = False
        self._window_x = 0
        self._window_y = 0

        root.title(WINDOW_TITLE)
        root.configure(bg=self.BG)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.begin_shutdown)
        root.report_callback_exception = self._tk_exception
        self._center(540, 460)

        icon = resource_path("recursos", "jh_studio.ico")
        if icon.is_file():
            try:
                root.iconbitmap(default=str(icon))
            except Exception:
                LOGGER.debug("Não foi possível aplicar o ícone da janela.", exc_info=True)

        panel = tk.Frame(root, bg=self.BG, padx=26, pady=22)
        panel.pack(fill="both", expand=True)

        tk.Label(panel, text="JH Studio", font=("Segoe UI", 22, "bold"), bg=self.BG, fg=self.TEXT, anchor="w").pack(fill="x")
        tk.Label(
            panel,
            text="Gestão local de produção audiovisual",
            font=("Segoe UI", 10),
            bg=self.BG,
            fg=self.MUTED,
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        self.status_label = tk.Label(
            panel,
            text="Iniciando o JH Studio...",
            font=("Segoe UI", 11, "bold"),
            bg=self.BG,
            fg=self.ACCENT,
            anchor="w",
            justify="left",
            wraplength=480,
        )
        self.status_label.pack(fill="x")

        self.detail_label = tk.Label(
            panel,
            text="Aguarde enquanto o banco de dados e o servidor local são preparados.",
            font=("Segoe UI", 9),
            bg=self.BG,
            fg=self.MUTED,
            anchor="w",
            justify="left",
            wraplength=480,
        )
        self.detail_label.pack(fill="x", pady=(4, 16))

        buttons = tk.Frame(panel, bg=self.BG)
        buttons.pack(fill="x")
        self.open_button = tk.Button(
            buttons,
            text="Abrir aplicativo",
            command=self.open_app,
            state="disabled",
            font=("Segoe UI", 10, "bold"),
            bg=self.ACCENT,
            fg="#ffffff",
            activebackground=self.ACCENT_ACTIVE,
            activeforeground="#ffffff",
            disabledforeground="#c9d1d9",
            relief="flat",
            bd=0,
            padx=18,
            pady=9,
            cursor="hand2",
        )
        self.open_button.pack(side="left")
        self.close_button = tk.Button(
            buttons,
            text="Encerrar aplicativo",
            command=self.begin_shutdown,
            font=("Segoe UI", 10),
            bg="#30363d",
            fg=self.TEXT,
            activebackground="#484f58",
            activeforeground=self.TEXT,
            relief="flat",
            bd=0,
            padx=18,
            pady=9,
            cursor="hand2",
        )
        self.close_button.pack(side="left", padx=(10, 0))

        footer = (
            "Os dados ficam em %LOCALAPPDATA%\\JHStudio. "
            "O servidor aceita conexões apenas deste computador."
        )
        tk.Label(
            panel,
            text=footer,
            font=("Segoe UI", 8),
            bg=self.BG,
            fg=self.MUTED,
            anchor="w",
            justify="left",
            wraplength=480,
        ).pack(side="bottom", fill="x", pady=(18, 0))
        self.panel = panel
        self.root.after_idle(self._fit_window)

    def _center(self, width: int, height: int) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        self._window_x = max(0, (screen_w - width) // 2)
        self._window_y = max(0, (screen_h - height) // 3)
        self.root.geometry(f"{width}x{height}+{self._window_x}+{self._window_y}")

    def _fit_window(self) -> None:
        """Ajusta a altura para todo o conteúdo ficar visível, mesmo com textos longos."""
        try:
            if not self.root.winfo_exists():
                return
            self.root.update_idletasks()
            required_h = max(460, self.panel.winfo_reqheight())
            self.root.geometry(f"540x{required_h}+{self._window_x}+{self._window_y}")
        except Exception:
            LOGGER.debug("Não foi possível ajustar a janela de controle.", exc_info=True)

    def _tk_exception(self, exc_type, exc_value, exc_tb) -> None:
        LOGGER.error("Erro na janela de controle: %s", "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))
        try:
            from tkinter import messagebox

            messagebox.showerror(WINDOW_TITLE, "Ocorreu um erro na janela de controle. Consulte o log do aplicativo.", parent=self.root)
        except Exception:
            pass

    def start(self) -> None:
        self.controller.start()
        self.root.after(100, self._poll)

    def _poll(self) -> None:
        if self._closing and self.root.winfo_exists() == 0:
            return
        try:
            while True:
                kind, payload = self.events.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        if not self._closing:
            self.root.after(100, self._poll)

    def _handle(self, kind: str, payload) -> None:
        if kind == "status":
            self.status_label.config(text=str(payload), fg=self.ACCENT)
            self.detail_label.config(text="Aguarde. Isso leva apenas alguns segundos.")
            self.root.after_idle(self._fit_window)
        elif kind == "ready":
            self.url = payload["url"]
            self.status_label.config(text="Disponível", fg=self.OK)
            browser_state = payload.get("browser", "ok")
            if browser_state == "disabled":
                browser_text = "Abertura automática do navegador desativada."
            elif browser_state == "failed":
                browser_text = "Se o navegador não abrir, clique em “Abrir aplicativo”."
            else:
                browser_text = "O navegador padrão foi aberto automaticamente."
            self.detail_label.config(text=f"Endereço local: {self.url}\n{browser_text}")
            self.open_button.config(state="normal")
            self.root.after_idle(self._fit_window)
        elif kind == "existing":
            self.url = payload["url"]
            LOGGER.info("Outra instância do JH Studio foi confirmada em %s; abrindo-a.", self.url)
            if not browser_disabled():
                open_browser(self.url)
            self.begin_shutdown()
        elif kind == "error":
            LOGGER.error("Erro exibido ao usuário: %s", payload)
            self.status_label.config(text="Não foi possível iniciar o JH Studio", fg=self.DANGER)
            self.detail_label.config(
                text=f"{payload}\nDetalhes técnicos: {self.log_path}"
            )
            self.open_button.config(state="disabled")
            self.close_button.config(text="Fechar")
            self.root.after_idle(self._fit_window)
            try:
                from tkinter import messagebox

                messagebox.showerror(
                    WINDOW_TITLE,
                    f"{payload}\n\nSe o problema continuar, consulte o log:\n{self.log_path}",
                    parent=self.root,
                )
            except Exception:
                pass
        elif kind == "stopped":
            try:
                self.root.destroy()
            except Exception:
                pass

    def open_app(self) -> None:
        if not self.url:
            return
        if open_browser(self.url):
            self.detail_label.config(text=f"Endereço local: {self.url}\nO navegador foi chamado novamente.")
        else:
            self.detail_label.config(
                text=f"Não foi possível abrir o navegador automaticamente.\nDigite este endereço no navegador: {self.url}"
            )

    def begin_shutdown(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.status_label.config(text="Encerrando o JH Studio...", fg=self.ACCENT)
        self.detail_label.config(text="Fechando o servidor local e salvando o estado com segurança.")
        self.open_button.config(state="disabled")
        self.close_button.config(state="disabled", text="Encerrando...")
        threading.Thread(target=self._shutdown_worker, name="jh-shutdown", daemon=True).start()
        self.root.after(100, self._poll_shutdown)

    def _shutdown_worker(self) -> None:
        try:
            self.controller.stop()
        except Exception:
            LOGGER.exception("Falha ao encerrar o servidor.")
        finally:
            remove_registry(self.data_dir)
            self.lock.release()
            LOGGER.info("JH Studio encerrado com segurança.")
            self.events.put(("stopped", None))

    def _poll_shutdown(self) -> None:
        try:
            while True:
                kind, _payload = self.events.get_nowait()
                if kind == "stopped":
                    try:
                        self.root.destroy()
                    except Exception:
                        pass
                    return
        except queue.Empty:
            pass
        try:
            self.root.after(100, self._poll_shutdown)
        except Exception:
            pass


def _reuse_existing(url: str) -> int:
    LOGGER.info("Instância do JH Studio já ativa em %s.", url)
    if browser_disabled():
        LOGGER.info("Navegador não aberto por JH_STUDIO_NO_BROWSER; instância existente preservada.")
    else:
        opened = open_browser(url)
        LOGGER.info("Navegador direcionado à instância existente: %s.", "ok" if opened else "falhou")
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
        "Iniciando JH Studio %s (empacotado=%s, dados=%s).",
        APP_VERSION,
        bool(getattr(sys, "frozen", False)),
        data_dir,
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
        app = create_app()
    except Exception as exc:
        LOGGER.error("Falha ao preparar a aplicação: %s\n%s", exc, traceback.format_exc())
        lock.release()
        show_native_error(
            WINDOW_TITLE,
            "Não foi possível preparar o banco de dados do JH Studio.\n\n"
            f"Verifique se a pasta {data_dir} pode ser gravada e consulte o log:\n{log_path}",
        )
        return 1

    import tkinter as tk

    root = tk.Tk()
    window = ControlWindow(root, app, data_dir, lock, queue.Queue(), log_path)
    window.start()
    try:
        root.mainloop()
    finally:
        try:
            remove_registry(data_dir)
        finally:
            lock.release()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
