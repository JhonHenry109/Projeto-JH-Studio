"""Proteções de requisição, cabeçalhos e validação de caminhos."""
from __future__ import annotations

import hmac
import os
import secrets
from pathlib import Path, PurePosixPath

from flask import Flask, request, session

from .errors import AppError, SecurityError, ValidationError

MODIFYING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
WRITE_ACTIONS = {"criar", "editar", "excluir", "arquivar", "restaurar"}

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
)


def csrf_token() -> str:
    token = session.get("_csrf")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf"] = token
    return token


def register_security(app: Flask) -> None:
    @app.before_request
    def protect_modifying_requests():
        if not request.path.startswith("/api/"):
            return None
        is_write = request.method in MODIFYING_METHODS
        # POST /api/projects/<id>/activate only changes the local session, but still requires the token.
        if is_write:
            sent = request.headers.get("X-CSRF-Token", "")
            expected = session.get("_csrf", "")
            if not sent or not expected or not hmac.compare_digest(sent, expected):
                raise SecurityError("Token de segurança ausente ou inválido. Recarregue a página e tente novamente.", code="csrf_invalido")
        return None

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response


def safe_rel_path(raw: str, *, field_label: str = "caminho relativo") -> str:
    """Aceita somente caminho relativo em formato POSIX, sem '..' e sem unidade."""
    if raw is None:
        raise ValidationError(f"Informe o {field_label}.")
    value = str(raw).strip().replace("\\", "/")
    if not value:
        raise ValidationError(f"Informe o {field_label}.")
    if "\x00" in value:
        raise ValidationError(f"O {field_label} contém caractere inválido.")
    if len(value) > 500:
        raise ValidationError(f"O {field_label} é muito longo.")
    if value.startswith("/") or value.startswith("~"):
        raise ValidationError(f"O {field_label} deve ser relativo à pasta do projeto.")
    if len(value) >= 2 and value[1] == ":":
        raise ValidationError(f"O {field_label} não pode conter unidade de disco.")
    parts = PurePosixPath(value).parts
    if not parts or any(part == ".." for part in parts):
        raise ValidationError(f"O {field_label} não pode sair da pasta do projeto.")
    return "/".join(part for part in parts if part != ".")


def resolve_under_root(root: str | Path, rel: str, *, must_exist: bool = False) -> Path:
    """Resolve um caminho relativo e garante que ele permaneça dentro da raiz autorizada."""
    root_path = Path(root).resolve()
    relative = safe_rel_path(rel)
    target = (root_path / relative).resolve()
    try:
        target.relative_to(root_path)
    except ValueError as exc:
        raise SecurityError("O caminho aponta para fora da pasta autorizada do projeto.") from exc
    if must_exist and not target.is_file():
        raise ValidationError("O arquivo não existe na pasta do projeto.")
    return target


def _protected_roots() -> list[Path]:
    candidates = []
    for env_name in ("WINDIR", "SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
        value = os.environ.get(env_name)
        if value:
            candidates.append(Path(value))
    return candidates


def validate_project_folder(raw: str | None) -> str | None:
    """Valida uma pasta escolhida explicitamente pelo usuário para um projeto.

    Rejeita unidades inteiras, a pasta pessoal do usuário e pastas do sistema.
    A pasta precisa existir e ser um diretório.
    """
    if raw is None:
        return None
    value = str(raw).strip()
    if not value:
        return None
    if len(value) > 1000 or "\x00" in value:
        raise ValidationError("Caminho de pasta inválido.")
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        raise ValidationError("Informe o caminho absoluto da pasta do projeto.")
    try:
        resolved = candidate.resolve()
    except OSError as exc:
        raise ValidationError("Não foi possível resolver o caminho da pasta.") from exc
    if not resolved.exists() or not resolved.is_dir():
        raise ValidationError("A pasta informada não existe ou não é um diretório.")
    if resolved.parent == resolved:
        raise ValidationError("Não é permitido usar a raiz de uma unidade como pasta de projeto.")
    try:
        home = Path.home().resolve()
    except RuntimeError:
        home = None
    if home is not None and resolved == home:
        raise ValidationError("Escolha uma pasta de projeto dentro da sua pasta pessoal, não a pasta pessoal inteira.")
    for protected in _protected_roots():
        try:
            protected_resolved = protected.resolve()
            resolved.relative_to(protected_resolved)
        except (OSError, ValueError):
            continue
        raise ValidationError("Não é permitido usar uma pasta do sistema como pasta de projeto.")
    return str(resolved)


def ensure_project_access_folder(project: dict) -> str:
    raw = project.get("folder_path")
    if not raw:
        raise AppError("Defina a pasta do projeto antes de usar os arquivos.", code="pasta_nao_configurada")
    try:
        resolved = Path(raw).resolve()
    except OSError as exc:
        raise AppError("A pasta do projeto não pôde ser resolvida.", code="pasta_invalida") from exc
    if not resolved.exists() or not resolved.is_dir():
        raise AppError("A pasta do projeto não existe mais no disco. Atualize o caminho do projeto.", code="pasta_ausente")
    return str(resolved)
