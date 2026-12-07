from __future__ import annotations

from typing import Any

from fastapi import HTTPException
from fastapi.responses import JSONResponse


class PublicApiError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        retryable: bool = False,
        details: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.details = details
        self.headers = headers

    def content(self) -> dict[str, Any]:
        error: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
        }
        if self.details is not None:
            error["details"] = self.details
        return {"error": error}


def not_found(resource: str) -> PublicApiError:
    return PublicApiError(404, "not_found", f"{resource} not found")


def conflict(message: str, code: str = "conflict") -> PublicApiError:
    return PublicApiError(409, code, message)


async def public_api_error_handler(request, exc: PublicApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.content(),
        headers=exc.headers,
    )


_STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "invalid_params",
    429: "rate_limited",
    500: "internal_error",
    502: "generator_unavailable",
    503: "upstream_unavailable",
    504: "operation_timeout",
}


def from_http_error(exc: HTTPException, *, conflict_code: str = "conflict") -> PublicApiError:
    code = (
        conflict_code
        if exc.status_code == 409
        else _STATUS_CODES.get(exc.status_code, "internal_error")
    )
    message = exc.detail if isinstance(exc.detail, str) else "request failed"
    return PublicApiError(
        exc.status_code,
        code,
        message,
        retryable=exc.status_code in {429, 500, 502, 503, 504},
        headers=exc.headers,
    )


async def public_validation_handler(request, exc) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    location = ".".join(str(item) for item in first.get("loc", []) if item != "body")
    message = str(first.get("msg", "invalid request")).removeprefix("Value error, ")
    if location:
        message = f"{location}: {message}"
    is_idempotency = any(str(item).lower() == "idempotency-key" for item in first.get("loc", []))
    return JSONResponse(
        status_code=400 if is_idempotency else 422,
        content={
            "error": {
                "code": "bad_request" if is_idempotency else "invalid_params",
                "message": message,
                "retryable": False,
            }
        },
    )


async def public_unhandled_handler(request, exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "internal_error",
                "message": "internal server error",
                "retryable": False,
            }
        },
    )
