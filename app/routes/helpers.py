"""Auxiliares para as rotas HTTP."""
from __future__ import annotations

from flask import request

from ..errors import ValidationError


def json_body(*, optional: bool = False) -> dict:
    data = request.get_json(silent=True)
    if data is None:
        if optional:
            return {}
        raise ValidationError("Envie os dados em formato JSON.")
    if not isinstance(data, dict):
        raise ValidationError("Envie os dados em formato JSON (objeto).")
    return data


def bool_query(name: str, default: bool = False) -> bool:
    raw = request.args.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "sim", "yes", "on"}


def int_arg(name: str, *, required: bool = False) -> int | None:
    raw = request.args.get(name)
    if raw is None or raw == "":
        if required:
            raise ValidationError("Parâmetro obrigatório ausente.")
        return None
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"Parâmetro {name} inválido.") from exc
    if value <= 0:
        raise ValidationError(f"Parâmetro {name} inválido.")
    return value
