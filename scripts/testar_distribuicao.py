"""Testa a distribuição portátil do JH Studio em um ambiente isolado.

Uso:
    .venv\\Scripts\\python.exe scripts\\testar_distribuicao.py

O teste extrai o ZIP para uma pasta temporária com espaços e acentos, usa um
LOCALAPPDATA temporário e um PATH mínimo (sem Python, sem ffprobe), inicia o
executável real, valida páginas/API/banco, testa instância única, conflito de
porta, persistência, encerramento seguro e mede desempenho.

Não altera o banco real do projeto nem processos de terceiros. Gera:
    REVISAO_CHATGPT/005_CORTES/resultados/testes_distribuicao.json
    REVISAO_CHATGPT/005_CORTES/resultados/testes_distribuicao.txt
    REVISAO_CHATGPT/005_CORTES/resultados/logs/*.log
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from http.cookiejar import CookieJar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ZIP = ROOT / "DISTRIBUICAO" / "1.3.0" / "JH-Studio-v1.3.0-Windows-x64.zip"
EVIDENCE_DIR = ROOT / "REVISAO_CHATGPT" / "005_CORTES"
RESULT_DIR = EVIDENCE_DIR / "resultados"
LOG_DIR = RESULT_DIR / "logs"
PAGE_PATHS = [
    ("/", "Visão geral"),
    ("/projetos", "Projetos"),
    ("/projetos/{id}/cenas", "Cenas"),
    ("/projetos/{id}/roteiros", "Roteiros e legendas"),
    ("/projetos/{id}/arquivos", "Arquivos"),
    ("/projetos/{id}/versoes", "Versões"),
    ("/projetos/{id}/checkpoints", "Checkpoints"),
    ("/projetos/{id}/renderizacoes", "Renderizações"),
    ("/projetos/{id}/validacao", "Validação"),
    ("/projetos/{id}/relatorios", "Relatórios e IA"),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sanitize(text: str, replacements: list[tuple[str, str]]) -> str:
    for old, new in replacements:
        if not old:
            continue
        text = text.replace(old, new)
        text = text.replace(old.replace("\\", "/"), new)
        text = text.replace(old.replace("/", "\\"), new)
    return text


def run_powershell(command: str, env_extra: dict | None = None) -> str:
    env = os.environ.copy()
    env.update(env_extra or {})
    completed = subprocess.run(
        [shutil.which("pwsh.exe") or "powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false);" + command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    if completed.returncode != 0:
        raise RuntimeError(f"PowerShell falhou: {completed.stderr.strip()[:500]}")
    return completed.stdout.strip()


def collect_system_info() -> dict:
    command = (
        "$os=Get-CimInstance Win32_OperatingSystem;"
        "$cpu=Get-CimInstance Win32_Processor | Select-Object -First 1;"
        "$cs=Get-CimInstance Win32_ComputerSystem;"
        "[pscustomobject]@{"
        "Sistema=$os.Caption;Versao=$os.Version;Build=$os.BuildNumber;"
        "RamTotalGB=[math]::Round($cs.TotalPhysicalMemory/1GB,2);"
        "RamLivreGB=[math]::Round($os.FreePhysicalMemory/1MB,2);"
        "Processador=$cpu.Name;Nucleos=$cpu.NumberOfCores;Logical=$cpu.NumberOfLogicalProcessors;"
        "Arquitetura=$os.OSArchitecture"
        "} | ConvertTo-Json -Compress"
    )
    data = json.loads(run_powershell(command))
    data["python_do_harness"] = platform.python_version()
    data["harness_elevado"] = is_elevated(os.getpid())
    return data


# ---------------------------------------------------------------- token elevation / CPU / memory
class _TOKEN_ELEVATION(ctypes.Structure):
    _fields_ = [("TokenIsElevated", ctypes.c_ulong)]


class _FILETIME(ctypes.Structure):
    _fields_ = [("low", ctypes.c_ulong), ("high", ctypes.c_ulong)]


class _PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", ctypes.c_ulong),
        ("PageFaultCount", ctypes.c_ulong),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


_KERNEL32 = ctypes.windll.kernel32
_ADVAPI32 = ctypes.windll.advapi32
_PSAPI = ctypes.windll.psapi
_KERNEL32.GetCurrentProcess.restype = ctypes.c_void_p
_KERNEL32.OpenProcess.restype = ctypes.c_void_p
_KERNEL32.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_bool, ctypes.c_ulong]
_KERNEL32.CloseHandle.argtypes = [ctypes.c_void_p]
_KERNEL32.GetProcessTimes.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
_ADVAPI32.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p)]
_ADVAPI32.GetTokenInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
_PSAPI.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong]


def is_elevated(pid: int | None = None) -> bool | None:
    if os.name != "nt":
        return None
    process_handle = None
    close_process = False
    try:
        if pid is None:
            process_handle = _KERNEL32.GetCurrentProcess()
        else:
            process_handle = _KERNEL32.OpenProcess(0x1000, False, int(pid))
            close_process = True
            if not process_handle:
                return None
        token = ctypes.c_void_p()
        if not _ADVAPI32.OpenProcessToken(process_handle, 0x0008, ctypes.byref(token)):
            return None
        try:
            elevation = _TOKEN_ELEVATION()
            size = ctypes.c_ulong(0)
            ok = _ADVAPI32.GetTokenInformation(token, 20, ctypes.byref(elevation), ctypes.sizeof(elevation), ctypes.byref(size))
            if not ok:
                return None
            return bool(elevation.TokenIsElevated)
        finally:
            _KERNEL32.CloseHandle(token)
    finally:
        if close_process and process_handle:
            _KERNEL32.CloseHandle(process_handle)


def process_cpu_seconds(pid: int) -> float:
    handle = _KERNEL32.OpenProcess(0x1000, False, int(pid))
    if not handle:
        raise OSError("OpenProcess falhou")
    try:
        creation, exit_time, kernel, user = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
        if not _KERNEL32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time), ctypes.byref(kernel), ctypes.byref(user)):
            raise OSError("GetProcessTimes falhou")
        def to_seconds(value: _FILETIME) -> float:
            return ((value.high << 32) + value.low) / 10_000_000
        return to_seconds(kernel) + to_seconds(user)
    finally:
        _KERNEL32.CloseHandle(handle)


def process_memory_mb(pid: int) -> dict:
    handle = _KERNEL32.OpenProcess(0x0410, False, int(pid))
    if not handle:
        raise OSError("OpenProcess falhou")
    try:
        counters = _PROCESS_MEMORY_COUNTERS_EX()
        counters.cb = ctypes.sizeof(counters)
        if not _PSAPI.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            raise OSError("GetProcessMemoryInfo falhou")
        return {
            "working_set_mb": round(counters.WorkingSetSize / (1024 * 1024), 2),
            "private_mb": round(counters.PrivateUsage / (1024 * 1024), 2),
            "peak_working_set_mb": round(counters.PeakWorkingSetSize / (1024 * 1024), 2),
        }
    finally:
        _KERNEL32.CloseHandle(handle)


# ---------------------------------------------------------------- HTTP client / window control
class ApiClient:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.jar = CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(self.jar))

    def request(self, method: str, path: str, *, payload=None, headers: dict | None = None, raw: bool = False):
        url = self.base_url + path
        data = None
        request_headers = {"User-Agent": "JH-Studio-Testes-Distribuicao", **(headers or {})}
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
        start = time.perf_counter()
        try:
            with self.opener.open(request, timeout=20) as response:
                status = response.status
                response_headers = {k.lower(): v for k, v in response.headers.items()}
                body = response.read()
        except urllib.error.HTTPError as error:
            status = error.code
            response_headers = {k.lower(): v for k, v in error.headers.items()}
            body = error.read()
        elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
        if raw:
            return {"status": status, "headers": response_headers, "body": body, "ms": elapsed_ms}
        try:
            parsed = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            parsed = None
        return {"status": status, "headers": response_headers, "body": body.decode("utf-8", errors="replace"), "json": parsed, "ms": elapsed_ms}


def find_process_windows(pid: int) -> list[tuple[int, str, str]]:
    user32 = ctypes.windll.user32
    found: list[tuple[int, str, str]] = []
    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def callback(hwnd, _lparam):
        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(process_id))
        if process_id.value == pid and user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, length + 1)
            class_name = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, class_name, 256)
            found.append((int(hwnd), title.value, class_name.value))
        return True

    user32.EnumWindows(enum_proc(callback), 0)
    return found


def request_close_window(pid: int) -> int:
    for hwnd, title, _class_name in find_process_windows(pid):
        if title == "JH Studio":
            ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
            return hwnd
    return 0


# ---------------------------------------------------------------- fake non-JH service for port conflict
class _FakeHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        body = b"servico externo de teste - nao e o JH Studio"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args):
        return


class FakeService:
    def __init__(self, port: int):
        self.port = port
        self.server = ThreadingHTTPServer(("127.0.0.1", port), _FakeHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, name="fake-service", daemon=True)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def alive(self) -> bool:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/", timeout=2) as response:
                return b"servico externo" in response.read()
        except Exception:
            return False


# ---------------------------------------------------------------- harness
class StepFailed(Exception):
    pass


class SkipStep(Exception):
    pass


class PackagedApp:
    def __init__(self, exe: Path, env: dict, data_dir: Path, log_path: Path, capture_name: str, collector: "Harness"):
        self.exe = exe
        self.env = env
        self.data_dir = data_dir
        self.log_path = log_path
        self.capture_name = capture_name
        self.collector = collector
        self.proc: subprocess.Popen | None = None
        self.port: int | None = None
        self.url: str | None = None
        self.startup_seconds: float | None = None
        self.api: ApiClient | None = None

    def start(self, timeout: float = 45.0) -> "PackagedApp":
        started = time.perf_counter()
        self.proc = subprocess.Popen([str(self.exe)], cwd=str(self.exe.parent), env=self.env)
        self.collector.active_proc = self.proc
        registry = self.data_dir / "config" / "instancia.json"
        deadline = time.monotonic() + timeout
        record = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"O executável encerrou antes de ficar pronto (código {self.proc.returncode}).")
            if registry.exists():
                try:
                    record = json.loads(registry.read_text(encoding="utf-8"))
                    if record.get("port"):
                        break
                except (OSError, ValueError):
                    pass
            time.sleep(0.05)
        if not record:
            raise TimeoutError(f"O JH Studio não ficou pronto em {timeout:.0f}s.")
        self.port = int(record["port"])
        self.url = f"http://127.0.0.1:{self.port}"
        self.api = ApiClient(self.url)
        health = self.api.request("GET", "/api/health")
        if health["status"] != 200 or not health["json"] or health["json"].get("identificador") != "jh-studio":
            raise RuntimeError(f"/api/health não confirmou a identidade: {health['status']} {health['body'][:200]}")
        self.startup_seconds = round(time.perf_counter() - started, 2)
        return self

    def close_gracefully(self, timeout: float = 20.0) -> dict:
        if not self.proc:
            raise RuntimeError("Processo não iniciado.")
        started = time.perf_counter()
        # A janela WebView2 fica pronta logo depois do servidor local.
        deadline = time.monotonic() + timeout
        while not any(w[1] == "JH Studio" for w in find_process_windows(self.proc.pid)):
            if self.proc.poll() is not None or time.monotonic() > deadline:
                break
            time.sleep(.15)
        windows = find_process_windows(self.proc.pid)
        hwnd = request_close_window(self.proc.pid)
        if not hwnd:
            raise RuntimeError(f"Janela de controle não encontrada para encerrar; janelas: {windows}")
        try:
            code = self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise TimeoutError("O aplicativo não encerrou após WM_CLOSE.")
        elapsed = round(time.perf_counter() - started, 2)
        if code != 0:
            raise RuntimeError(f"Encerramento retornou código {code}.")
        registry_exists = (self.data_dir / "config" / "instancia.json").exists()
        if registry_exists:
            raise RuntimeError("O registro de instância não foi removido no encerramento.")
        if not self._port_closed():
            raise RuntimeError("A porta continuou aceitando conexões após o encerramento.")
        self.collector.active_proc = None
        if self.capture_name:
            self.collector.save_log(self.log_path, self.capture_name)
        return {"shutdown_seconds": elapsed, "exit_code": code, "porta_liberada": True, "registro_removido": True}

    def _port_closed(self) -> bool:
        if not self.port:
            return True
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.3)
        try:
            return sock.connect_ex(("127.0.0.1", self.port)) != 0
        except OSError:
            return True
        finally:
            sock.close()

    def kill_if_needed(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.kill()
                self.proc.wait(timeout=5)
            except Exception:
                pass


class Harness:
    def __init__(self, zip_path: Path):
        self.zip_path = zip_path.resolve()
        self.checks: list[dict] = []
        self.measurements: dict = {}
        self.system_info: dict = {}
        self.active_proc: subprocess.Popen | None = None
        self.fake_service: FakeService | None = None
        self.replacements: list[tuple[str, str]] = []
        self.base: Path | None = None
        self.started_at = utc_now()
        self.t0 = time.perf_counter()

    def record(self, ident: str, name: str, status: str, details: str = "", **data):
        entry = {"id": ident, "nome": name, "status": status, "detalhes": details}
        if data:
            entry["dados"] = data
        self.checks.append(entry)
        print(f"[{status.upper()}] {ident} — {name}: {details}", flush=True)

    def step(self, ident: str, name: str, function):
        try:
            result = function()
            details = result if isinstance(result, str) else (result or {}).get("detalhes", "Conforme esperado.")
            extra = result if isinstance(result, dict) else {}
            extra.pop("detalhes", None)
            self.record(ident, name, "aprovado", details, **extra)
            return result
        except SkipStep as exc:
            self.record(ident, name, "nao_verificado", str(exc))
            return None
        except Exception as exc:
            details = f"{type(exc).__name__}: {exc}"
            self.record(ident, name, "falhou", details)
            raise StepFailed(f"{ident}: {details}") from exc

    def skip(self, ident: str, name: str, details: str):
        self.record(ident, name, "nao_verificado", details)

    def save_log(self, log_path: Path, name: str):
        if not log_path.exists():
            return
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        text = sanitize(log_path.read_text(encoding="utf-8", errors="replace"), self.replacements)
        (LOG_DIR / name).write_text(text, encoding="utf-8")

    def _minimal_env(self, localappdata: Path) -> dict:
        base = self.base
        assert base is not None
        temp_dir = base / "Temp Sistema"
        temp_dir.mkdir(parents=True, exist_ok=True)
        appdata = base / "AppData Roaming"
        appdata.mkdir(parents=True, exist_ok=True)
        return {
            "SystemRoot": r"C:\Windows",
            "WINDIR": r"C:\Windows",
            "SystemDrive": "C:",
            "ComSpec": r"C:\Windows\System32\cmd.exe",
            "PATHEXT": ".COM;.EXE;.BAT;.CMD",
            "PATH": r"C:\Windows\System32;C:\Windows",
            "OS": "Windows_NT",
            "PROCESSOR_ARCHITECTURE": "AMD64",
            "NUMBER_OF_PROCESSORS": str(os.cpu_count() or 4),
            "LOCALAPPDATA": str(localappdata),
            "APPDATA": str(appdata),
            "USERPROFILE": str(base / "Perfil Outro Usuário"),
            "TEMP": str(temp_dir),
            "TMP": str(temp_dir),
            "JH_STUDIO_NO_BROWSER": "1",
        }

    def _verify_loopback_listeners(self, pid: int) -> list[dict]:
        command = (
            "$c = @(Get-NetTCPConnection -OwningProcess ([int]$env:JH_TEST_PID) -State Listen -ErrorAction SilentlyContinue | "
            "Select-Object LocalAddress,LocalPort); $c | ConvertTo-Json -Compress"
        )
        output = run_powershell(command, {"JH_TEST_PID": str(pid)})
        if not output:
            return []
        parsed = json.loads(output)
        if isinstance(parsed, dict):
            parsed = [parsed]
        return parsed

    def _db_counts(self, database: Path) -> dict:
        connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
        connection.row_factory = sqlite3.Row
        try:
            counts = {
                "projects": connection.execute("SELECT COUNT(*) AS n FROM projects").fetchone()["n"],
                "scenes": connection.execute("SELECT COUNT(*) AS n FROM scenes").fetchone()["n"],
                "files": connection.execute("SELECT COUNT(*) AS n FROM files").fetchone()["n"],
                "versions": connection.execute("SELECT COUNT(*) AS n FROM versions").fetchone()["n"],
                "checkpoints": connection.execute("SELECT COUNT(*) AS n FROM checkpoints").fetchone()["n"],
                "renders": connection.execute("SELECT COUNT(*) AS n FROM renders").fetchone()["n"],
                "schema": connection.execute("SELECT COALESCE(MAX(version),0) AS v FROM schema_migrations").fetchone()["v"],
            }
            demo = connection.execute("SELECT id, name, demo_key FROM projects WHERE demo_key IS NOT NULL").fetchone()
            counts["demo"] = dict(demo) if demo else None
            if demo:
                validation = connection.execute(
                    "SELECT status, summary_json FROM validations WHERE project_id = ? ORDER BY id DESC LIMIT 1", (demo["id"],)
                ).fetchone()
                if validation:
                    summary = json.loads(validation["summary_json"])
                    counts["validation"] = {
                        "status": validation["status"],
                        "errors": summary.get("errors"),
                        "warnings": summary.get("warnings"),
                        "checks_not_verified": summary.get("checks_not_verified"),
                        "issues_total": summary.get("issues_total"),
                    }
            return counts
        finally:
            connection.close()

    def _http_json(self, api: ApiClient, method: str, path: str, token: str = "", payload=None):
        headers = {"X-CSRF-Token": token} if token else {}
        response = api.request(method, path, payload=payload, headers=headers)
        return response

    def _wait_job(self, api: ApiClient, project_id: int, timeout: float = 30.0) -> tuple[dict, float]:
        started = time.perf_counter()
        deadline = time.monotonic() + timeout
        latest = None
        while time.monotonic() < deadline:
            latest = api.request("GET", f"/api/projects/{project_id}/inventory/status")["json"]["job"]
            if latest and latest["state"] in {"done", "error"}:
                return latest, time.perf_counter() - started
            time.sleep(0.03)
        raise TimeoutError(f"Job de inventário não terminou: {latest}")

    def _playwright_check(self, base_url: str, demo_id: int) -> dict | None:
        try:
            from playwright.sync_api import expect, sync_playwright
        except Exception:
            return None
        errors = []
        started = time.perf_counter()
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            context = browser.new_context(base_url=base_url, viewport={"width": 1366, "height": 900}, locale="pt-BR")
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
            page.on("console", lambda message: errors.append(f"console: {message.text}") if message.type == "error" and not message.text.startswith("Failed to load resource") else None)
            page.goto(f"/projetos/{demo_id}/cenas", wait_until="domcontentloaded")
            expect(page.locator("#scenes-tbody tr")).to_have_count(16, timeout=12000)
            page.goto("/", wait_until="domcontentloaded")
            expect(page.locator("#project-hero")).to_contain_text("A Última Sessão", timeout=12000)
            expect(page.locator("#m-scenes")).to_contain_text("4 / 16", timeout=12000)
            page.goto("/projetos", wait_until="domcontentloaded")
            expect(page.locator("#projects-grid")).to_be_visible(timeout=12000)
            expect(page.locator("#projects-grid")).to_contain_text("A Última Sessão", timeout=12000)
            title = page.title()
            context.close()
            browser.close()
        elapsed = round(time.perf_counter() - started, 2)
        if errors:
            raise AssertionError(f"Erros de JavaScript/console na interface empacotada: {errors}")
        return {"segundos": elapsed, "paginas": ["cenas", "visão geral", "projetos"], "titulo": title, "erros_console": 0}

    def run(self):
        RESULT_DIR.mkdir(parents=True, exist_ok=True)
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.system_info = collect_system_info()

        temp_root = Path(tempfile.mkdtemp(prefix="JH Studio Testes ç ã "))
        self.base = temp_root / "Ambiente Isolado"
        self.base.mkdir(parents=True)
        self.replacements = [
            (str(ROOT), "<PROJETO>"),
            (str(self.base), "<AMBIENTE_ISOLADO>"),
            (str(temp_root), "<TEMP_TESTES>"),
            (str(Path.home()), "%USERPROFILE%"),
        ]

        extract_dir = self.base / "Cópia Extraída com Espaços e Açúcar"
        extract_dir.mkdir(parents=True)
        bundle_dir = extract_dir / "JH-Studio"

        zinfo: dict = {}

        def step_zip():
            if not self.zip_path.is_file():
                raise FileNotFoundError(f"ZIP não encontrado: {self.zip_path}")
            if self.zip_path != DEFAULT_ZIP.resolve():
                raise AssertionError("Use apenas a montagem local desta versão.")
            sums_file = self.zip_path.with_name("SHA256SUMS.txt")
            expected = sums_file.read_text(encoding="utf-8").splitlines()[0].split()[0]
            if sha256_file(self.zip_path) != expected:
                raise AssertionError("Integridade do pacote não confirmada.")
            with zipfile.ZipFile(self.zip_path) as archive:
                if len(archive.infolist())>6000 or sum(item.file_size for item in archive.infolist())>350*1024**2:
                    raise AssertionError("Tamanho de pacote inesperado.")
                bad = archive.testzip()
                if bad:
                    raise AssertionError(f"Entrada corrompida no ZIP: {bad}")
                names = archive.namelist()
                if any(name.startswith("/") or ".." in Path(name).parts or ":" in name for name in names):
                    raise AssertionError("O ZIP contém caminho absoluto ou inseguro.")
                for name in names:
                    parts = Path(name).parts
                    if (not parts or parts[0] != "JH-Studio" or "\\" in name or
                            any(p.endswith((" ", ".")) or Path(p).is_reserved() for p in parts) or
                            not (extract_dir / name).resolve().is_relative_to(extract_dir)):
                        raise AssertionError("Caminho inesperado no pacote.")
                archive.extractall(extract_dir)
            zinfo.update(
                zip_nome=self.zip_path.name,
                zip_tamanho_bytes=self.zip_path.stat().st_size,
                zip_sha256=sha256_file(self.zip_path),
                zip_entradas=len(names),
            )
            exe = bundle_dir / "JH-Studio.exe"
            if not exe.is_file():
                raise AssertionError("JH-Studio.exe não encontrado após extrair o ZIP.")
            header = exe.read_bytes()
            pe_offset = int.from_bytes(header[0x3C:0x40], "little")
            machine = int.from_bytes(header[pe_offset + 4 : pe_offset + 6], "little")
            if machine != 0x8664:
                raise AssertionError(f"Executável não é x64 (machine=0x{machine:04x}).")
            zinfo["exe_sha256"] = sha256_file(exe)
            zinfo["exe_tamanho_bytes"] = exe.stat().st_size
            zinfo["exe_arquitetura_pe"] = "x64 (0x8664)"
            for required in ["LEIA-ME.txt", "INFORMACOES_DA_VERSAO.txt", "LICENCAS/COMPONENTES_E_LICENCAS.md", "LICENCAS/Python.txt", "LICENCAS/Tcl_Tk_license.terms"]:
                if not (bundle_dir / required).is_file():
                    raise AssertionError(f"Arquivo obrigatório ausente na distribuição: {required}")
            return {"detalhes": f"ZIP íntegro com {len(names)} entradas; executável PE x64 com {zinfo['exe_tamanho_bytes']} bytes.", **zinfo}

        def step_content_audit():
            forbidden_files = []
            personal_hits = []
            total_files = 0
            total_bytes = 0
            for path in bundle_dir.rglob("*"):
                if path.is_file():
                    total_files += 1
                    total_bytes += path.stat().st_size
                    suffix = path.suffix.lower()
                    if suffix in {".sqlite3", ".db", ".sqlite3-wal", ".sqlite3-shm", ".pfx", ".p12", ".pem", ".key"}:
                        forbidden_files.append(str(path.relative_to(bundle_dir)))
                    if suffix in {".py", ".txt", ".md", ".html", ".js", ".css", ".json", ".terms", ".bat", ".ps1", ".spec"}:
                        text = path.read_text(encoding="utf-8", errors="ignore")
                        for needle in ("joaov", "projetos programacao", "projeto 45"):
                            if needle in text.lower():
                                personal_hits.append(f"{path.relative_to(bundle_dir)}:{needle}")
            for binary in [bundle_dir / "JH-Studio.exe", bundle_dir / "Recursos internos" / "base_library.zip"]:
                content = binary.read_bytes().lower()
                for needle in (b"joaov", b"projetos programacao", b"projeto 45", b"users\\joaov"):
                    if needle in content:
                        personal_hits.append(f"{binary.name}:{needle.decode()}")
            if forbidden_files:
                raise AssertionError(f"Arquivos proibidos encontrados: {forbidden_files[:10]}")
            if personal_hits:
                raise AssertionError(f"Possível dado pessoal/caminho particular encontrado: {personal_hits[:10]}")
            version_files = list(bundle_dir.rglob("ffprobe.exe")) + list(bundle_dir.rglob("ffmpeg.exe"))
            if version_files:
                raise AssertionError(f"FFprobe/FFmpeg não deveriam estar no pacote: {version_files}")
            zinfo.update(pasta_arquivos=total_files, pasta_tamanho_bytes=total_bytes)
            return {"detalhes": f"{total_files} arquivos, {total_bytes} bytes; sem banco pessoal, credenciais, caminhos particulares, FFprobe ou FFmpeg.", "arquivos": total_files, "bytes": total_bytes}

        def step_hashes_and_metadata():
            manifest_path = ROOT / "DISTRIBUICAO" / "1.3.0" / "manifesto_distribuicao.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            if manifest["artefatos"]["zip"]["sha256"] != zinfo["zip_sha256"]:
                raise AssertionError("Hash do ZIP diverge do manifesto.")
            if manifest["artefatos"]["executavel"]["sha256"] != zinfo["exe_sha256"]:
                raise AssertionError("Hash do executável diverge do manifesto.")
            sums = {}
            for line in (ROOT / "DISTRIBUICAO" / "1.3.0" / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
                digest, name = line.split("  ", 1)
                sums[name] = digest
            if sums.get(self.zip_path.name) != zinfo["zip_sha256"]:
                raise AssertionError("SHA256SUMS.txt não confere com o ZIP.")
            if sums.get("JH-Studio/JH-Studio.exe") != zinfo["exe_sha256"]:
                raise AssertionError("SHA256SUMS.txt não confere com o executável.")
            version_output = run_powershell(
                "$v=(Get-Item -LiteralPath $env:JH_TEST_PATH).VersionInfo;"
                "[pscustomobject]@{FileVersion=$v.FileVersion;ProductVersion=$v.ProductVersion;ProductName=$v.ProductName;"
                "FileDescription=$v.FileDescription;CompanyName=$v.CompanyName;OriginalFilename=$v.OriginalFilename} | ConvertTo-Json -Compress",
                {"JH_TEST_PATH": str(bundle_dir / "JH-Studio.exe")},
            )
            version = json.loads(version_output)
            if not str(version.get("FileVersion", "")).startswith("1.3.0"):
                raise AssertionError(f"Versão PE inesperada: {version}")
            signature_output = run_powershell(
                "$s=Get-AuthenticodeSignature -FilePath ([WildcardPattern]::Escape($env:JH_TEST_PATH)) -ErrorAction Stop;"
                "[pscustomobject]@{Status=[string]$s.Status;StatusMessage=$s.StatusMessage;"
                "Signatario=if($s.SignerCertificate){$s.SignerCertificate.Subject}else{$null}} | ConvertTo-Json -Compress",
                {"JH_TEST_PATH": str(bundle_dir / "JH-Studio.exe")},
            )
            signature = json.loads(signature_output)
            if signature["Status"] != "NotSigned":
                raise AssertionError(f"Assinatura inesperada: {signature}")
            zinfo.update(versao_pe=version, assinatura_authenticode=signature)
            return {"detalhes": f"Hashes conferem; versão PE {version['FileVersion']}; Authenticode: {signature['Status']} (sem signatário).", "versao": version, "assinatura": signature}

        try:
            self.step("INT-01", "ZIP íntegro, caminhos seguros e executável PE x64", step_zip)
            self.step("INT-02", "Conteúdo sem dados privados, banco pessoal, credenciais ou FFmpeg/FFprobe", step_content_audit)
            self.step("INT-03", "SHA256SUMS e manifesto conferem; metadados PE e Authenticode", step_hashes_and_metadata)

            local_main = self.base / "LocalAppData Usuário Ç"
            env_main = self._minimal_env(local_main)
            data_main = local_main / "JHStudio"
            exe = bundle_dir / "JH-Studio.exe"
            app = PackagedApp(exe, env_main, data_main, data_main / "logs" / "jh_studio.log", "01_primeira_execucao.log", self)
            try:
                # ---------------- first run
                def step_first_start():
                    app.start(timeout=45)
                    self.measurements["primeira_inicializacao_s"] = app.startup_seconds
                    health = app.api.request("GET", "/api/health")
                    payload = health["json"]
                    if health["status"] != 200 or not payload:
                        raise AssertionError(f"Health inválido: {health['status']}")
                    if payload.get("aplicacao") != "JH Studio" or payload.get("identificador") != "jh-studio" or payload.get("status") != "ok":
                        raise AssertionError(f"Identidade inesperada: {payload}")
                    if payload.get("versao") != "1.3.0" or payload.get("schema") != 1 or payload.get("api") != 1:
                        raise AssertionError(f"Versão/schema inesperados: {payload}")
                    if payload.get("ffprobe_disponivel") is not False:
                        raise AssertionError("FFprobe não deveria estar disponível no PATH mínimo.")
                    headers = health["headers"]
                    required = ["content-security-policy", "x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy", "cache-control"]
                    missing = [name for name in required if name not in headers]
                    if missing:
                        raise AssertionError(f"Cabeçalhos de segurança ausentes: {missing}")
                    if "default-src 'self'" not in headers["content-security-policy"] or headers.get("cache-control") != "no-store":
                        raise AssertionError("CSP ou Cache-Control inesperados.")
                    zinfo["health"] = payload
                    return {"detalhes": f"Servidor pronto em {app.startup_seconds}s em {app.url}; identidade e cabeçalhos confirmados; FFprobe ausente como esperado.", "porta": app.port, "inicio_s": app.startup_seconds, "health": payload}

                self.step("EXE-01", "Primeira execução: servidor, identidade, versão, schema e cabeçalhos", step_first_start)

                def step_data_layout():
                    expected_dirs = ["banco", "config", "logs", "demo", "temp"]
                    missing = [name for name in expected_dirs if not (data_main / name).is_dir()]
                    if missing:
                        raise AssertionError(f"Pastas ausentes: {missing}")
                    if not (data_main / "banco" / "jh_studio.sqlite3").is_file():
                        raise AssertionError("Banco não criado em banco/.")
                    if not (data_main / "config" / "secret_key").is_file() or not (data_main / "config" / "demo_inicial.json").is_file():
                        raise AssertionError("Configurações iniciais ausentes.")
                    if (data_main / "instance").exists():
                        raise AssertionError("Estrutura antiga instance/ foi criada.")
                    demo_files = [p for p in (data_main / "demo" / "projeto_demonstracao").rglob("*") if p.is_file()]
                    if len(demo_files) != 18:
                        raise AssertionError(f"Esperados 18 arquivos demonstrativos, encontrados {len(demo_files)}.")
                    if (bundle_dir / "Recursos internos" / "banco").exists():
                        raise AssertionError("Dados persistentes foram gravados dentro da pasta do programa.")
                    return {"detalhes": "banco/, config/, logs/, demo/ (18 arquivos) e temp/ criados em %LOCALAPPDATA%\\JHStudio; nada persistente na pasta do programa.", "pastas": expected_dirs}

                self.step("DAD-01", "Layout de dados do usuário separado e demo copiada", step_data_layout)

                def step_db_counts():
                    counts = self._db_counts(data_main / "banco" / "jh_studio.sqlite3")
                    if counts["projects"] != 1 or not counts["demo"] or counts["demo"]["demo_key"] != "documental-a-ultima-sessao":
                        raise AssertionError(f"Projeto demonstrativo não foi carregado corretamente: {counts}")
                    expected = {"scenes": 16, "files": 19, "versions": 3, "checkpoints": 2, "renders": 5, "schema": 1}
                    mismatches = {k: (counts.get(k), v) for k, v in expected.items() if counts.get(k) != v}
                    if mismatches:
                        raise AssertionError(f"Contagens divergentes: {mismatches}")
                    validation = counts.get("validation") or {}
                    if validation.get("errors") != 10 or validation.get("warnings") != 2 or validation.get("checks_not_verified") != 1:
                        raise AssertionError(f"Validação inicial inesperada sem FFprobe: {validation}")
                    self.measurements["banco_inicial"] = counts
                    return {
                        "detalhes": "16 cenas, 19 arquivos, 3 versões, 2 checkpoints, 5 renderizações; validação com 10 erros e 2 avisos (1 verificação de FPS não verificada sem FFprobe).",
                        "contagens": counts,
                    }

                self.step("DAD-02", "Banco inicializado e demonstração fictícia carregada na primeira execução", step_db_counts)

                def step_pages():
                    projects = app.api.request("GET", "/api/projects")["json"]["projects"]
                    demo = [p for p in projects if p.get("demo_key") == "documental-a-ultima-sessao"]
                    if len(demo) != 1:
                        raise AssertionError("Projeto demonstrativo não listado pela API.")
                    demo_id = int(demo[0]["id"])
                    zinfo["demo_id"] = demo_id
                    timings = []
                    for template, label in PAGE_PATHS:
                        path = template.format(id=demo_id)
                        response = app.api.request("GET", path)
                        if response["status"] != 200 or "JH Studio" not in response["body"] or "Traceback" in response["body"]:
                            raise AssertionError(f"Página {path} falhou: HTTP {response['status']}")
                        if "1.3.0 · Dados neste computador" not in response["body"]:
                            raise AssertionError("Versão do rodapé diferente da versão do executável.")
                        timings.append({"pagina": path, "rotulo": label, "ms": response["ms"], "bytes": len(response["body"])})
                    for static_path in ["/static/css/style.css", "/static/js/app.js", "/static/js/dashboard.js", "/static/favicon.svg"]:
                        response = app.api.request("GET", static_path, raw=True)
                        if response["status"] != 200 or not response["body"]:
                            raise AssertionError(f"Recurso estático falhou: {static_path}")
                    self.measurements["paginas_primeira_execucao"] = timings
                    max_ms = max(item["ms"] for item in timings)
                    return {"detalhes": f"10 páginas e recursos estáticos responderam HTTP 200; maior tempo {max_ms} ms.", "tempos_ms": timings}

                self.step("UI-01", "Dez páginas e recursos estáticos servidos pelo executável", step_pages)

                def step_loopback_and_process():
                    listeners = self._verify_loopback_listeners(app.proc.pid)
                    if not listeners:
                        raise AssertionError("Nenhum listener encontrado para o processo.")
                    non_loopback = [item for item in listeners if item.get("LocalAddress") not in {"127.0.0.1", "::1"}]
                    if non_loopback:
                        raise AssertionError(f"Listener fora de loopback: {listeners}")
                    if not any(int(item.get("LocalPort", 0)) == app.port for item in listeners):
                        raise AssertionError(f"Listener da porta {app.port} não encontrado: {listeners}")
                    elevated = is_elevated(app.proc.pid)
                    if elevated:
                        raise AssertionError("O processo está elevado; o teste deveria rodar sem privilégios administrativos.")
                    if elevated is None:
                        raise AssertionError("Não foi possível confirmar ausência de elevação.")
                    return {"detalhes": f"Somente loopback ({listeners}); processo sem elevação administrativa (TokenElevation=0).", "listeners": listeners, "elevado": elevated}

                self.step("SEG-01", "Servidor restrito a 127.0.0.1 e executando sem privilégios administrativos", step_loopback_and_process)

                def step_csrf_and_paths():
                    no_token = app.api.request("POST", "/api/projects", payload={"name": "Sem token"})
                    if no_token["status"] != 403:
                        raise AssertionError(f"Escrita sem CSRF deveria retornar 403, retornou {no_token['status']}")
                    csrf = app.api.request("GET", "/api/csrf")
                    token = csrf["json"]["csrf_token"]
                    zinfo["csrf_token_length"] = len(token)
                    blocked = self._http_json(app.api, "POST", "/api/projects", token, {"name": "Pasta do sistema", "folder_path": r"C:\Windows\System32"})
                    if blocked["status"] != 400:
                        raise AssertionError(f"Pasta do sistema deveria ser recusada com 400, retornou {blocked['status']}")
                    return {"detalhes": "POST sem token bloqueado (403); pasta C:\\Windows\\System32 recusada (400); token CSRF obtido para a sessão.", "csrf_token_bytes": len(token)}

                self.step("SEG-02", "CSRF e validação de pasta do sistema no executável", step_csrf_and_paths)

                def step_playwright():
                    result = self._playwright_check(app.url, zinfo["demo_id"])
                    if result is None:
                        raise SkipStep("Playwright/Edge headless não disponível no ambiente de testes.")
                    self.measurements["navegador_empacotado"] = result
                    return {"detalhes": f"Edge headless abriu cenas (16 linhas), visão geral e projetos em {result['segundos']}s, sem erros de console/CSP.", **result}

                self.step("UI-02", "Interface completa em Edge headless contra o servidor empacotado", step_playwright)

                def step_second_instance():
                    second = subprocess.Popen([str(exe)], cwd=str(exe.parent), env=env_main)
                    try:
                        code = second.wait(timeout=20)
                    except subprocess.TimeoutExpired:
                        second.kill()
                        raise AssertionError("A segunda execução não terminou; deveria detectar a instância existente.")
                    if code != 0:
                        raise AssertionError(f"Segunda execução retornou código {code}.")
                    health = app.api.request("GET", "/api/health")
                    if health["status"] != 200 or health["json"]["identificador"] != "jh-studio":
                        raise AssertionError("A instância original não continuou saudável após a segunda execução.")
                    log_text = (data_main / "logs" / "jh_studio.log").read_text(encoding="utf-8", errors="replace")
                    if "Instância do JH Studio já ativa" not in log_text:
                        raise AssertionError("O log não registra a reutilização da instância existente.")
                    self.save_log(data_main / "logs" / "jh_studio.log", "02_instancia_existente.log")
                    return {"detalhes": f"Segunda execução terminou com código {code} sem criar outro servidor; a instância existente (porta {app.port}) foi confirmada e preservada.", "codigo_saida": code}

                self.step("EXE-02", "Segunda execução reutiliza a instância existente após confirmar identidade", step_second_instance)

                # ---------------- persistence via API, graceful shutdown and warm restart
                created_project: dict = {}

                def step_create_project_and_close():
                    csrf_token = app.api.request("GET", "/api/csrf")["json"]["csrf_token"]
                    project_folder = self.base / "Projeto Persistente ç"
                    project_folder.mkdir(parents=True)
                    (project_folder / "leia.txt").write_text("Arquivo de teste persistente.", encoding="utf-8")
                    created = self._http_json(
                        app.api,
                        "POST",
                        "/api/projects",
                        csrf_token,
                        {
                            "name": "Projeto Persistente ç",
                            "folder_path": str(project_folder),
                            "description": "Criado pelo teste da distribuição.",
                            "status": "producao",
                            "fps": 24,
                            "planned_duration_seconds": 60,
                        },
                    )
                    if created["status"] != 201:
                        raise AssertionError(f"Falha ao criar projeto: {created['status']} {created['body'][:300]}")
                    project = created["json"]
                    created_project.update(project)
                    scene = self._http_json(
                        app.api,
                        "POST",
                        f"/api/projects/{project['id']}/scenes",
                        csrf_token,
                        {"code": "P01", "title": "Cena persistente ç", "start_seconds": 0, "end_seconds": 10, "status": "planejada"},
                    )
                    if scene["status"] != 201:
                        raise AssertionError(f"Falha ao criar cena: {scene['status']} {scene['body'][:300]}")
                    created_project["scene_id"] = scene["json"]["id"]
                    closed = app.close_gracefully()
                    self.measurements["encerramento_s"] = closed["shutdown_seconds"]
                    return {"detalhes": f"Projeto e cena criados pela API; WM_CLOSE encerrou em {closed['shutdown_seconds']}s com código 0, porta liberada e registro removido.", **closed}

                self.step("EXE-03", "Criação de dados, encerramento seguro pela janela e liberação de porta/trava", step_create_project_and_close)
            finally:
                app.kill_if_needed()
                self.active_proc = None

            # ---------------- warm restart
            warm = PackagedApp(exe, env_main, data_main, data_main / "logs" / "jh_studio.log", "", self)
            app = warm
            try:
                def step_warm_restart():
                    warm.start(timeout=45)
                    self.measurements["reinicio_quente_s"] = warm.startup_seconds
                    projects = warm.api.request("GET", "/api/projects")["json"]["projects"]
                    names = [p["name"] for p in projects]
                    if "Projeto Persistente ç" not in names:
                        raise AssertionError(f"Projeto criado não persistiu: {names}")
                    if sum(1 for p in projects if p.get("demo_key") == "documental-a-ultima-sessao") != 1:
                        raise AssertionError(f"Demonstração duplicada ou ausente após reinício: {names}")
                    scenes = warm.api.request("GET", f"/api/projects/{created_project['id']}/scenes")["json"]["scenes"]
                    if not any(scene["code"] == "P01" and scene["title"] == "Cena persistente ç" for scene in scenes):
                        raise AssertionError("Cena criada não persistiu.")
                    marker = json.loads((data_main / "config" / "demo_inicial.json").read_text(encoding="utf-8"))
                    if marker.get("resultado") != "carregado":
                        raise AssertionError("O marcador de primeira execução foi alterado.")
                    return {"detalhes": f"Reinício em {warm.startup_seconds}s manteve projeto e cena; demo não foi duplicada e o marcador de primeira execução foi respeitado.", "inicio_s": warm.startup_seconds, "projetos": names, "porta": warm.port}

                self.step("EXE-04", "Persistência após reiniciar e proteção contra recarga da demonstração", step_warm_restart)

                # ---------------- performance
                def step_performance():
                    pid = warm.proc.pid
                    # Páginas e API
                    demo_id = zinfo["demo_id"]
                    page_times = []
                    for template, _label in PAGE_PATHS:
                        response = warm.api.request("GET", template.format(id=demo_id))
                        if response["status"] != 200:
                            raise AssertionError(f"Página {template} falhou no reinício.")
                        page_times.append(response["ms"])
                    api_times = []
                    for _ in range(5):
                        response = warm.api.request("GET", "/api/dashboard")
                        if response["status"] != 200:
                            raise AssertionError("Dashboard API falhou.")
                        api_times.append(response["ms"])
                    memory_idle = process_memory_mb(pid)
                    cpu0, wall0 = process_cpu_seconds(pid), time.perf_counter()
                    time.sleep(5.0)
                    cpu1, wall1 = process_cpu_seconds(pid), time.perf_counter()
                    cpu_idle_pct = round((cpu1 - cpu0) / (wall1 - wall0) * 100, 2)

                    # Pasta de desempenho: 1 arquivo de 64 MiB + 40 arquivos pequenos
                    perf_folder = self.base / "Mídia Desempenho ç"
                    (perf_folder / "video").mkdir(parents=True)
                    (perf_folder / "docs").mkdir()
                    chunk = bytes(range(256)) * 4096  # 1 MiB determinístico
                    large_path = perf_folder / "video" / "material_grande.bin"
                    with large_path.open("wb") as handle:
                        for _ in range(64):
                            handle.write(chunk)
                            handle.flush()
                    (perf_folder / "docs" / "roteiro.txt").write_text("Roteiro de teste de desempenho.\n" * 200, encoding="utf-8")
                    for index in range(19):
                        (perf_folder / "video" / f"cena_{index:02d}.mp4").write_bytes(bytes([index % 256]) * 32768)
                    for index in range(20):
                        (perf_folder / "docs" / f"nota_{index:02d}.md").write_text(f"# Nota {index}\n" + "texto " * 500, encoding="utf-8")
                    total_bytes = sum(p.stat().st_size for p in perf_folder.rglob("*") if p.is_file())
                    csrf_token = warm.api.request("GET", "/api/csrf")["json"]["csrf_token"]
                    created = self._http_json(
                        warm.api,
                        "POST",
                        "/api/projects",
                        csrf_token,
                        {"name": "Projeto Desempenho ç", "folder_path": str(perf_folder), "status": "producao", "fps": 30, "planned_duration_seconds": 300},
                    )
                    if created["status"] != 201:
                        raise AssertionError(f"Projeto de desempenho não criado: {created['body'][:300]}")
                    perf_id = created["json"]["id"]
                    cpu_scan0 = process_cpu_seconds(pid)
                    scan = self._http_json(warm.api, "POST", f"/api/projects/{perf_id}/inventory/scan", csrf_token, {"calculate_hashes": False})
                    if scan["status"] != 202:
                        raise AssertionError(f"Scan não iniciou: {scan['status']}")
                    scan_job, scan_elapsed = self._wait_job(warm.api, perf_id, timeout=30)
                    if scan_job["state"] != "done":
                        raise AssertionError(f"Scan falhou: {scan_job.get('error')}")
                    cpu_scan1 = process_cpu_seconds(pid)
                    files_response = warm.api.request("GET", f"/api/projects/{perf_id}/files")["json"]
                    if files_response["total"] != 41:
                        raise AssertionError(f"Inventário esperava 41 arquivos, obteve {files_response['total']}")
                    cpu_hash0 = process_cpu_seconds(pid)
                    hash_request = self._http_json(warm.api, "POST", f"/api/projects/{perf_id}/inventory/hash", csrf_token, {"only_missing": True})
                    if hash_request["status"] != 202:
                        raise AssertionError(f"Hash não iniciou: {hash_request['status']}")
                    hash_job, hash_elapsed = self._wait_job(warm.api, perf_id, timeout=60)
                    if hash_job["state"] != "done":
                        raise AssertionError(f"Hash falhou: {hash_job.get('error')}")
                    cpu_hash1 = process_cpu_seconds(pid)
                    hashed_count = (hash_job.get("result") or {}).get("hashed")
                    if hashed_count != 41:
                        raise AssertionError(f"Hashes esperados: 41; obtidos: {hashed_count}")
                    memory_after = process_memory_mb(pid)
                    perf = {
                        "arquivos": 41,
                        "bytes_totais": total_bytes,
                        "arquivo_grande_bytes": large_path.stat().st_size,
                        "paginas_ms": page_times,
                        "paginas_media_ms": round(sum(page_times) / len(page_times), 1),
                        "paginas_max_ms": max(page_times),
                        "dashboard_api_ms": api_times,
                        "dashboard_api_media_ms": round(sum(api_times) / len(api_times), 1),
                        "ram_ociosa_working_set_mb": memory_idle["working_set_mb"],
                        "ram_ociosa_privada_mb": memory_idle["private_mb"],
                        "ram_apos_inventario_working_set_mb": memory_after["working_set_mb"],
                        "ram_apos_inventario_privada_mb": memory_after["private_mb"],
                        "cpu_ociosa_percentual_1_nucleo": cpu_idle_pct,
                        "inventario_s": round(scan_elapsed, 3),
                        "inventario_cpu_s": round(cpu_scan1 - cpu_scan0, 3),
                        "hash_s": round(hash_elapsed, 3),
                        "hash_cpu_s": round(cpu_hash1 - cpu_hash0, 3),
                        "hash_mb_por_s": round((total_bytes / (1024 * 1024)) / hash_elapsed, 1) if hash_elapsed else None,
                    }
                    self.measurements["desempenho"] = perf
                    return {
                        "detalhes": (
                            f"RAM ociosa {perf['ram_ociosa_working_set_mb']} MB (working set); CPU ociosa {cpu_idle_pct}%; "
                            f"páginas média {perf['paginas_media_ms']} ms (máx {perf['paginas_max_ms']} ms); "
                            f"inventário de 41 arquivos/{round(total_bytes/1048576,1)} MiB em {perf['inventario_s']}s; "
                            f"hash SHA-256 de {round(total_bytes/1048576,1)} MiB em {perf['hash_s']}s ({perf['hash_mb_por_s']} MiB/s)."
                        ),
                        **perf,
                    }

                self.step("DES-01", "Medições reais de página, RAM, CPU em repouso, inventário e hash de 64 MiB", step_performance)

                def step_close_warm():
                    closed = warm.close_gracefully()
                    self.save_log(data_main / "logs" / "jh_studio.log", "03_reinicio_quente_e_desempenho.log")
                    return {"detalhes": f"Segundo encerramento seguro em {closed['shutdown_seconds']}s; porta e registro liberados.", **closed}

                self.step("EXE-05", "Encerramento seguro após uso intenso", step_close_warm)
            finally:
                warm.kill_if_needed()
                self.active_proc = None

            # ---------------- port conflict test (fresh profile, fake service)
            conflict_local = self.base / "LocalAppData Conflito ç"
            env_conflict = self._minimal_env(conflict_local)
            data_conflict = conflict_local / "JHStudio"

            def choose_fake_port() -> int:
                for port in range(5000, 5021):
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    try:
                        sock.bind(("127.0.0.1", port))
                        sock.close()
                        return port
                    except OSError:
                        sock.close()
                raise AssertionError("Não há porta livre entre 5000 e 5020 para o serviço falso.")

            fake_port = choose_fake_port()
            self.fake_service = FakeService(fake_port).start()

            conflict_app = PackagedApp(exe, env_conflict, data_conflict, data_conflict / "logs" / "jh_studio.log", "04_conflito_de_porta.log", self)
            app = conflict_app
            try:
                def step_port_conflict():
                    conflict_app.start(timeout=45)
                    if conflict_app.port in {5000, fake_port}:
                        raise AssertionError(f"Escolheu porta conflitante: {conflict_app.port} (serviço falso em {fake_port}).")
                    if not self.fake_service.alive():
                        raise AssertionError("O serviço falso foi derrubado pelo JH Studio (não deveria).")
                    health = conflict_app.api.request("GET", "/api/health")
                    if health["status"] != 200 or health["json"].get("identificador") != "jh-studio":
                        raise AssertionError("Health inválido na porta alternativa.")
                    log_text = (data_conflict / "logs" / "jh_studio.log").read_text(encoding="utf-8", errors="replace")
                    if "ocupada por outro serviço" not in log_text:
                        raise AssertionError("O log não registra a porta ocupada e a alternativa.")
                    closed = conflict_app.close_gracefully(timeout=20)
                    self.fake_service.stop()
                    self.fake_service = None
                    self.save_log(data_conflict / "logs" / "jh_studio.log", "04_conflito_de_porta.log")
                    self.measurements["conflito_porta"] = {
                        "porta_servico_falso": fake_port,
                        "porta_escolhida": conflict_app.port,
                        "inicio_s": conflict_app.startup_seconds,
                        "encerramento_s": closed["shutdown_seconds"],
                    }
                    return {
                        "detalhes": f"Serviço falso em {fake_port} e porta 5000 ocupada; JH Studio escolheu {conflict_app.port}, preservou o serviço falso e encerrou com segurança.",
                        "porta_servico_falso": fake_port,
                        "porta_escolhida": conflict_app.port,
                        "servico_falso_preservado": True,
                    }

                self.step("EXE-06", "Conflito de porta: ignora serviço estranho, usa porta alternativa e não encerra terceiros", step_port_conflict)
            finally:
                conflict_app.kill_if_needed()
                if self.fake_service:
                    self.fake_service.stop()
                    self.fake_service = None
                self.active_proc = None

            zinfo["base_teste"] = str(self.base)
        finally:
            if self.active_proc is not None and self.active_proc.poll() is None:
                try:
                    self.active_proc.kill()
                except Exception:
                    pass
            if self.fake_service:
                self.fake_service.stop()

        # ---------------- environment limitations (explicitly not verified)
        self.skip("AMB-01", "Windows recém-instalado / máquina virtual limpa", "Não havia Windows Sandbox nem VM limpa autorizada. O teste usou cópia isolada na máquina atual (Windows 11), com PATH mínimo sem Python/FFprobe e LOCALAPPDATA temporário; não é prova em Windows recém-instalado.")
        self.skip("AMB-02", "Execução com a rede/internet fisicamente desconectada", "Não foi desligada a rede do computador do usuário. O aplicativo só abre servidor em 127.0.0.1 e não possui chamadas de rede externas no código; a abertura do navegador padrão é feita pelo sistema operacional.")
        self.skip("AMB-03", "Outro usuário real do Windows e Windows 10", "Não foram criadas contas de usuário nem máquinas virtuais. Caminhos com espaços/acentos e perfis simulados por variáveis de ambiente foram testados; Windows 10 não foi executado.")
        self.skip("AMB-04", "Navegador padrão aberto visualmente na área de trabalho", "Os testes automatizados usaram JH_STUDIO_NO_BROWSER=1. A chamada de abertura do navegador é registrada no log; a confirmação visual do navegador padrão é manual.")

        self.zinfo = zinfo

    def write_results(self, fatal: str | None = None):
        duration = round(time.perf_counter() - self.t0, 2)
        failed = [c for c in self.checks if c["status"] == "falhou"]
        passed = [c for c in self.checks if c["status"] == "aprovado"]
        skipped = [c for c in self.checks if c["status"] == "nao_verificado"]
        summary = {
            "data_execucao_utc": self.started_at,
            "duracao_total_s": duration,
            "ambiente": self.system_info,
            "resultado": "falhou" if failed or fatal else "aprovado",
            "totais": {"aprovados": len(passed), "falhos": len(failed), "nao_verificados": len(skipped)},
            "medicoes": self.measurements,
            "distribuicao": getattr(self, "zinfo", {}),
            "verificacoes": self.checks,
            "falha_fatal": fatal,
            "observacao": "Os caminhos pessoais foram substituídos por marcadores (<PROJETO>, <AMBIENTE_ISOLADO>, %USERPROFILE%).",
        }
        json_text = sanitize(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", self.replacements)
        (RESULT_DIR / "testes_distribuicao.json").write_text(json_text, encoding="utf-8")
        lines = [
            "TESTES DA DISTRIBUIÇÃO PORTÁTIL — JH STUDIO 1.3.0",
            f"Execução (UTC): {self.started_at}",
            f"Duração total: {duration}s",
            f"Resultado: {summary['resultado'].upper()}",
            f"Totais: {len(passed)} aprovados, {len(failed)} falhos, {len(skipped)} não verificados",
            "",
            "AMBIENTE",
            json.dumps(self.system_info, ensure_ascii=False, indent=2),
            "",
            "VERIFICAÇÕES",
        ]
        for check in self.checks:
            lines.append(f"[{check['status']}] {check['id']} — {check['nome']}")
            lines.append(f"    {check['detalhes']}")
        if self.measurements:
            lines += ["", "MEDIÇÕES", json.dumps(self.measurements, ensure_ascii=False, indent=2)]
        if fatal:
            lines += ["", "FALHA FATAL", fatal]
        text = sanitize("\n".join(lines) + "\n", self.replacements)
        (RESULT_DIR / "testes_distribuicao.txt").write_text(text, encoding="utf-8")
        print(f"\nResultado salvo em {RESULT_DIR / 'testes_distribuicao.json'}", flush=True)
        print(f"Resumo: {summary['resultado'].upper()} — {len(passed)} aprovados, {len(failed)} falhos, {len(skipped)} não verificados.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Testa a distribuição portátil do JH Studio em ambiente isolado.")
    parser.add_argument("--zip", default=str(DEFAULT_ZIP), help="Caminho do ZIP portátil.")
    args = parser.parse_args()
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    harness = Harness(Path(args.zip))
    fatal = None
    try:
        harness.run()
    except StepFailed as exc:
        fatal = str(exc)
    except Exception as exc:
        fatal = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    finally:
        harness.write_results(fatal)
    return 1 if fatal else 0


if __name__ == "__main__":
    raise SystemExit(main())
