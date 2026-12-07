from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader

from ..config import get_settings
from ..database import DbDep
from ..redis import RedisDep, fixed_window_limit
from ..users.models import User
from .errors import PublicApiError
from .models import ApiKey
from .service import get_active_by_key, touch_key

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


@dataclass(frozen=True)
class PublicPrincipal:
    user: User
    api_key: ApiKey

    @property
    def scopes(self) -> set[str]:
        return set(self.api_key.scopes)


async def public_auth(
    request: Request, db: DbDep, raw: Annotated[str | None, Security(_api_key_header)]
) -> PublicPrincipal:
    if not raw:
        raise PublicApiError(401, "unauthorized", "missing X-API-Key")
    record = await get_active_by_key(db, raw)
    if record is None:
        raise PublicApiError(401, "unauthorized", "unknown or revoked API key")
    user = await db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise PublicApiError(403, "forbidden", "key owner is unavailable")
    await touch_key(db, record)
    return PublicPrincipal(user=user, api_key=record)


async def _rate_limit(redis, principal: PublicPrincipal, kind: str) -> None:
    settings = get_settings()
    limit = settings.public_post_per_minute if kind == "post" else settings.public_get_per_minute
    allowed = await fixed_window_limit(
        redis, f"rate:public:{kind}:{principal.api_key.id}", limit, 60
    )
    if not allowed:
        retry_after = max(1, await redis.ttl(f"rate:public:{kind}:{principal.api_key.id}"))
        raise PublicApiError(
            429,
            "rate_limited",
            f"public {kind.upper()} rate limit exceeded",
            retryable=True,
            headers={"Retry-After": str(retry_after)},
        )


def _require_read(principal: PublicPrincipal) -> None:
    if "read" not in principal.scopes:
        raise PublicApiError(403, "forbidden", "read scope is required")


async def public_read(
    request: Request,
    redis: RedisDep,
    principal: Annotated[PublicPrincipal, Depends(public_auth)],
) -> PublicPrincipal:
    _require_read(principal)
    await _rate_limit(redis, principal, "get")
    return principal


async def public_write(
    request: Request,
    redis: RedisDep,
    principal: Annotated[PublicPrincipal, Depends(public_auth)],
) -> PublicPrincipal:
    _require_read(principal)
    await _rate_limit(redis, principal, "post")
    if "write" not in principal.scopes:
        raise PublicApiError(403, "forbidden", "write scope is required")
    return principal


async def public_analysis(
    request: Request,
    redis: RedisDep,
    principal: Annotated[PublicPrincipal, Depends(public_auth)],
) -> PublicPrincipal:
    _require_read(principal)
    await _rate_limit(redis, principal, "post")
    return principal


PublicAuth = Annotated[PublicPrincipal, Depends(public_auth)]
PublicRead = Annotated[PublicPrincipal, Depends(public_read)]
PublicWrite = Annotated[PublicPrincipal, Depends(public_write)]
PublicAnalysis = Annotated[PublicPrincipal, Depends(public_analysis)]
