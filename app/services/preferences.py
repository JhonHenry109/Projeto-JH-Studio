"""Preferências locais, independentes do esquema da produção."""
import json
import os
import tempfile
import threading
from pathlib import Path

from flask import current_app
from ..errors import AppError, ValidationError

_LOCK = threading.Lock()
_OPTIONS = {
    "motion": ("full", "balanced", "economy", "reduced"),
    "density": ("normal", "compact"),
    "rail": ("open", "folded"),
}


def _path():
    return Path(current_app.config["DATABASE"]).with_suffix(".view.json")


def _valid(key, value):
    if key == "project":
        return type(value) is int and 0 < value < 2**63
    return key in _OPTIONS and value in _OPTIONS[key]


def read_view():
    try:
        path = _path()
        if path.is_symlink() or path.stat().st_size > 1024:
            return {}
        values = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(values, dict):
            return {k: v for k, v in values.items() if _valid(k, v)}
    except (OSError, ValueError, RecursionError):
        pass
    return {}


def save_view(changes):
    if not changes or any(not _valid(k, v) for k, v in changes.items()):
        raise ValidationError("Preferência inválida.")
    path = _path()
    temporary = None
    with _LOCK:
        values = read_view() | changes
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
                temporary = Path(output.name)
                output.write(json.dumps(values).encode())
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, path)
        except OSError as exc:
            if temporary:
                temporary.unlink(missing_ok=True)
            raise AppError("Não foi possível gravar as preferências locais.") from exc
    return values
