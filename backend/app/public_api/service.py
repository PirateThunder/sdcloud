import secrets
import uuid
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import utc_now
from ..exceptions import ConflictError, NotFoundError
from ..users.models import User
from .models import ApiKey

MAX_ACTIVE_KEYS = 5
_LAST_USED_INTERVAL = timedelta(minutes=1)


def normalize_scopes(scopes: list[str]) -> list[str]:
    selected = set(scopes)
    if not selected or not selected <= {"read", "write"}:
        raise ValueError("scopes must contain read and/or write")
    if "write" in selected:
        selected.add("read")
    return [scope for scope in ("read", "write") if scope in selected]


async def create_api_key(
    db: AsyncSession, user: User, name: str, scopes: list[str]
) -> tuple[str, ApiKey]:
    normalized = normalize_scopes(scopes)
    await db.execute(select(User).where(User.id == user.id).with_for_update())
    active_count = await db.scalar(
        select(func.count(ApiKey.id)).where(ApiKey.user_id == user.id, ApiKey.revoked_at.is_(None))
    )
    if int(active_count or 0) >= MAX_ACTIVE_KEYS:
        raise ConflictError(f"no more than {MAX_ACTIVE_KEYS} active API keys are allowed")
    raw = f"sd_{secrets.token_urlsafe(24)}"
    record = ApiKey(
        user_id=user.id,
        name=name,
        prefix=raw[:12],
        key_hash=hash_key(raw),
        scopes=normalized,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return raw, record


def hash_key(raw: str) -> str:
    import hashlib

    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def get_active_by_key(db: AsyncSession, raw: str) -> ApiKey | None:
    if not raw.startswith("sd_"):
        return None
    return await db.scalar(
        select(ApiKey).where(ApiKey.key_hash == hash_key(raw), ApiKey.revoked_at.is_(None))
    )


async def touch_key(db: AsyncSession, record: ApiKey) -> None:
    now = utc_now()
    if record.last_used_at is None or now - record.last_used_at >= _LAST_USED_INTERVAL:
        record.last_used_at = now
        await db.commit()


async def revoke_key(db: AsyncSession, user: User, key_id: uuid.UUID) -> None:
    record = await db.scalar(select(ApiKey).where(ApiKey.id == key_id, ApiKey.user_id == user.id))
    if record is None:
        raise NotFoundError("API key not found")
    if record.revoked_at is None:
        record.revoked_at = utc_now()
        await db.commit()


__all__ = [
    "MAX_ACTIVE_KEYS",
    "create_api_key",
    "get_active_by_key",
    "hash_key",
    "normalize_scopes",
    "revoke_key",
    "touch_key",
]
