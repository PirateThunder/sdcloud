import uuid

from fastapi import APIRouter, Response, status
from sqlalchemy import select

from ..auth.dependencies import CurrentUser
from ..database import DbDep
from .models import ApiKey
from .schemas import ApiKeyCreate, ApiKeyCreatedOut, ApiKeyOut
from .service import create_api_key, normalize_scopes, revoke_key

router = APIRouter(prefix="/api-keys", tags=["API keys"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ApiKeyCreatedOut)
async def create_key(body: ApiKeyCreate, db: DbDep, user: CurrentUser) -> ApiKeyCreatedOut:
    raw, record = await create_api_key(db, user, body.name, normalize_scopes(body.scopes))
    return ApiKeyCreatedOut(
        **ApiKeyOut.model_validate(record).model_dump(),
        key=raw,
    )


@router.get("", response_model=list[ApiKeyOut])
async def list_keys(db: DbDep, user: CurrentUser) -> list[ApiKey]:
    return list(
        (
            await db.scalars(
                select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())
            )
        ).all()
    )


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_user_key(key_id: uuid.UUID, db: DbDep, user: CurrentUser) -> Response:
    await revoke_key(db, user, key_id)
    return Response(status_code=204)
