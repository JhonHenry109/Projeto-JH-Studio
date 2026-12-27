"""Erros de negócio com status HTTP associado."""
from __future__ import annotations


class AppError(Exception):
    status = 400
    code = "requisicao_invalida"

    def __init__(self, message: str, *, code: str | None = None, status: int | None = None):
        super().__init__(message)
        self.message = message
        if code:
            self.code = code
        if status:
            self.status = status


class ValidationError(AppError):
    status = 400
    code = "dados_invalidos"


class NotFoundError(AppError):
    status = 404
    code = "nao_encontrado"


class ConflictError(AppError):
    status = 409
    code = "conflito"


class SecurityError(AppError):
    status = 403
    code = "acesso_negado"
