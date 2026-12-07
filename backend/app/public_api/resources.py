import math
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..conversations.models import Conversation, Message
from ..generations.models import Generation
from ..models.models import Model, ModelVersion
from ..models.service import latest_version
from ..runs import ACTIVE_STATUSES
from ..simulations.models import Simulation
from ..simulations.service import simulation_out as internal_simulation_out
from ..users.models import User
from .api_schemas import (
    AccountLimits,
    AccountOut,
    ConversationOut,
    GenerationOut,
    GenerationResult,
    GenerationUsage,
    SimulationOut,
)
from .dependencies import PublicPrincipal


def public_status(status: str) -> str:
    return "running" if status == "submitted" else status


async def check_active_quota(
    db: AsyncSession, user: User, kind: Literal["generations", "simulations"]
) -> None:
    settings = get_settings()
    model = Generation if kind == "generations" else Simulation
    limit = (
        settings.public_active_generations
        if kind == "generations"
        else settings.public_active_simulations
    )
    await db.execute(select(User).where(User.id == user.id).with_for_update())
    active = await db.scalar(
        select(func.count(model.id)).where(
            model.owner_id == user.id, model.status.in_(ACTIVE_STATUSES)
        )
    )
    if int(active or 0) >= limit:
        raise HTTPException(
            429,
            f"too many active {kind}",
            headers={"Retry-After": "10" if kind == "generations" else "5"},
        )


async def account_out(db: AsyncSession, principal: PublicPrincipal) -> AccountOut:
    settings = get_settings()
    generations = await db.scalar(
        select(func.count(Generation.id)).where(
            Generation.owner_id == principal.user.id, Generation.status.in_(ACTIVE_STATUSES)
        )
    )
    simulations = await db.scalar(
        select(func.count(Simulation.id)).where(
            Simulation.owner_id == principal.user.id, Simulation.status.in_(ACTIVE_STATUSES)
        )
    )
    return AccountOut(
        id=principal.user.id,
        email=principal.user.email,
        scopes=principal.api_key.scopes,
        limits=AccountLimits(
            post_per_minute=settings.public_post_per_minute,
            get_per_minute=settings.public_get_per_minute,
            active_generations=settings.public_active_generations,
            active_simulations=settings.public_active_simulations,
            generation_per_hour=settings.generation_per_hour,
            simulation_per_hour=settings.simulation_per_hour,
            current_active_generations=int(generations or 0),
            current_active_simulations=int(simulations or 0),
        ),
    )


async def conversation_out(db: AsyncSession, conversation: Conversation) -> ConversationOut:
    model = await db.scalar(
        select(Model)
        .where(Model.conversation_id == conversation.id)
        .order_by(Model.updated_at.desc())
        .limit(1)
    )
    version = await latest_version(db, model.id) if model else None
    return ConversationOut(
        id=conversation.id,
        title=conversation.title,
        latest_model_id=model.id if model else None,
        latest_version_id=version.id if version else None,
        last_message_at=conversation.last_message_at,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


def usage_out(usage: dict | None) -> GenerationUsage | None:
    if not isinstance(usage, dict):
        return None
    totals = usage.get("totals")
    totals = totals if isinstance(totals, dict) else usage
    allowed = {}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens", "reasoning_tokens", "cost"):
        value = totals.get(key)
        if isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value):
            allowed[key] = value
    calls = usage.get("calls")
    calls = calls if isinstance(calls, list) else []
    for key, source in (("model", "model"), ("upstream_provider", "upstream_provider")):
        values = sorted(
            {
                item[source].strip()
                for item in calls
                if isinstance(item, dict)
                and isinstance(item.get(source), str)
                and item[source].strip()
            }
        )
        if isinstance(totals.get(key), str) and totals[key].strip():
            values.append(totals[key].strip())
        if values:
            allowed[key] = ", ".join(dict.fromkeys(values))[:500]
    return GenerationUsage.model_validate(allowed) if allowed else None


async def generation_out(db: AsyncSession, generation: Generation) -> GenerationOut:
    version = await db.scalar(
        select(ModelVersion).where(ModelVersion.generation_id == generation.id)
    )
    message = await db.get(Message, generation.assistant_message_id)
    result = None
    if generation.status == "done" and message is not None:
        kind = generation.result_kind or ("model" if version else "answer")
        result = GenerationResult(
            kind=kind,
            assistant_text=message.content,
            model_id=version.model_id if version else None,
            model_version_id=version.id if version else None,
            version=version.version if version else None,
            canonical_model_url=f"/public/v1/model-versions/{version.id}" if version else None,
        )
    return GenerationOut(
        id=generation.id,
        conversation_id=generation.conversation_id,
        user_message_id=generation.user_message_id,
        assistant_message_id=generation.assistant_message_id,
        retry_of_id=generation.retry_of_id,
        status=public_status(generation.status),
        stage=generation.stage,
        attempt=generation.attempt,
        created_at=generation.created_at,
        started_at=generation.started_at,
        finished_at=generation.finished_at,
        result=result,
        usage=usage_out(generation.usage),
        error=generation.error,
        status_url=f"/public/v1/generations/{generation.id}",
    )


def simulation_out(simulation: Simulation) -> SimulationOut:
    return SimulationOut(
        **internal_simulation_out(simulation).model_dump(exclude={"status"}),
        status=public_status(simulation.status),
        status_url=f"/public/v1/simulations/{simulation.id}",
    )


async def find_idempotent_generation(db: AsyncSession, user: User, key: str) -> Generation | None:
    return await db.scalar(
        select(Generation).where(Generation.owner_id == user.id, Generation.idempotency_key == key)
    )


async def find_idempotent_simulation(db: AsyncSession, user: User, key: str) -> Simulation | None:
    return await db.scalar(
        select(Simulation).where(Simulation.owner_id == user.id, Simulation.idempotency_key == key)
    )
