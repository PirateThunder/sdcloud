from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from starlette.exceptions import HTTPException

from .errors import (
    PublicApiError,
    from_http_error,
    public_api_error_handler,
    public_unhandled_handler,
    public_validation_handler,
)
from .router import router

public_app = FastAPI(
    title="sdCloud Public API",
    version="1.0.0",
    description=(
        "Generate, inspect, modify, simulate and export system dynamics models. "
        "Use X-API-Key and an Idempotency-Key for every POST. "
        "Long operations are polled through their status_url."
    ),
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json",
    servers=[{"url": "/public/v1"}],
)
public_app.include_router(router)
public_app.add_exception_handler(PublicApiError, public_api_error_handler)
public_app.add_exception_handler(RequestValidationError, public_validation_handler)
public_app.add_exception_handler(Exception, public_unhandled_handler)


@public_app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    code = "idempotency_conflict" if "idempotency" in str(exc.detail).lower() else "conflict"
    error = from_http_error(exc, conflict_code=code)
    return await public_api_error_handler(request, error)


@public_app.get("/docs", include_in_schema=False)
async def docs() -> HTMLResponse:
    return HTMLResponse(
        """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>sdCloud Public API</title>
</head>
<body>
  <div id="app"></div>
  <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
  <script>
    Scalar.createApiReference('#app', {
      url: '/public/v1/openapi.json',
      theme: 'default'
    });
  </script>
</body>
</html>"""
    )
