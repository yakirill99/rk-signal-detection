"""Типизированные ошибки API (план T5.4). Никаких голых except Exception без re-raise."""

from __future__ import annotations


class ApiError(Exception):
    """Базовая ошибка с HTTP-кодом и человекочитаемым телом."""

    status_code = 500
    error = "internal_error"

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class NotFound(ApiError):
    status_code = 404
    error = "not_found"


class BadRequest(ApiError):
    status_code = 400
    error = "bad_request"


class ArtifactsMissing(ApiError):
    status_code = 503
    error = "artifacts_missing"


class UnprocessableEntity(ApiError):
    status_code = 422
    error = "unprocessable"
