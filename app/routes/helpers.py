"""Auxiliares para as rotas HTTP."""
from __future__ import annotations

from flask import request

from ..errors import ValidationError


def json_body(*, optional: bool = False) -> dict:
    try:
        data = request.get_json(silent=True)
    except RecursionError as exc:
        raise ValidationError("Estrutura JSON muito profunda.") from exc
    if data is None:
        if optional and not request.get_data():
            return {}
        raise ValidationError("Envie os dados em formato JSON.")
    if not isinstance(data, dict):
        raise ValidationError("Envie os dados em formato JSON (objeto).")
    # Validação iterativa para rejeitar texto que não pode ir para o SQLite.
    pending = [(data, 0)]
    while pending:
        obj, depth = pending.pop()
        if depth > 12:
            raise ValidationError("Estrutura JSON muito profunda.")
        if isinstance(obj, dict):
            pending.extend((value, depth+1) for pair in obj.items() for value in pair)
        elif isinstance(obj, list):
            pending.extend((value, depth+1) for value in obj)
        elif isinstance(obj, str):
            try:
                obj.encode("utf-8")
            except UnicodeError as exc:
                raise ValidationError("Texto inválido.") from exc
            if "\x00" in obj:
                raise ValidationError("Texto inválido.")
        elif type(obj) is int and not -(2**63) <= obj < 2**63:
            raise ValidationError("Número fora dos limites.")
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
    if not 0 < value < 2**63:
        raise ValidationError(f"Parâmetro {name} inválido.")
    return value
