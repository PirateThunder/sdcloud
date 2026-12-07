import csv
import hashlib
import io
import json
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Header, Query, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..clients.generator import GeneratorClient, GeneratorError
from ..conversations.models import Conversation, Message
from ..conversations.service import conversation_messages, owned_conversation
from ..database import DbDep
from ..exceptions import ConflictError
from ..generations.models import Generation
from ..generations.service import create_generation, owned_generation, retry_generation
from ..generations.tasks import kick_generation
from ..models.models import Model, ModelVersion
from ..models.schemas import ModelListItem, ModelVersionDetail
from ..models.service import (
    latest_version,
    model_list_item,
    owned_model,
    owned_version,
    version_detail,
    version_list_item,
)
from ..redis import RedisDep
from ..simulations.models import Simulation
from ..simulations.service import create_simulation, owned_simulation, retry_simulation
from ..simulations.tasks import kick_simulation
from .api_schemas import (
    AccountOut,
    AnalysisOut,
    AnalysisRequest,
    ConversationCreate,
    ConversationOut,
    ConversationPage,
    GenerationOut,
    GenerationPage,
    MessageCreate,
    MessageOut,
    MessagePage,
    ModelGenerateRequest,
    ModelPage,
    Pagination,
    SimulationCreate,
    SimulationOut,
    SimulationPage,
    VersionPage,
)
from .dependencies import PublicAnalysis, PublicPrincipal, PublicRead, PublicWrite
from .errors import PublicApiError, conflict
from .resources import (
    account_out,
    check_active_quota,
    conversation_out,
    find_idempotent_generation,
    find_idempotent_simulation,
    generation_out,
    simulation_out,
)

router = APIRouter(tags=["Public API v1"])
IdempotencyKey = Annotated[
    str,
    Header(alias="Idempotency-Key", min_length=8, max_length=200, pattern=r"^[ -~]+$"),
]
Page = Annotated[Pagination, Query()]
_EXPORTS = {
    "python": ("model.py", "text/x-python; charset=utf-8"),
    "vensim": ("model.mdl", "text/plain; charset=utf-8"),
    "xmile": ("model.xmile", "application/xml; charset=utf-8"),
}


def _download(content: str, filename: str, media_type: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/me", response_model=AccountOut)
async def me(db: DbDep, principal: PublicRead) -> AccountOut:
    return await account_out(db, principal)


@router.post("/conversations", response_model=ConversationOut)
async def create_conversation(
    body: ConversationCreate,
    response: Response,
    db: DbDep,
    principal: PublicWrite,
    idempotency_key: IdempotencyKey,
) -> ConversationOut:
    title = body.title.strip() if body.title and body.title.strip() else "New conversation"
    existing = await db.scalar(
        select(Conversation).where(
            Conversation.owner_id == principal.user.id,
            Conversation.public_idempotency_key == idempotency_key,
        )
    )
    if existing:
        if existing.title != title:
            raise conflict(
                "Idempotency-Key was already used with a different request", "idempotency_conflict"
            )
        response.status_code = 200
        return await conversation_out(db, existing)
    conversation = Conversation(
        owner_id=principal.user.id, title=title, public_idempotency_key=idempotency_key
    )
    db.add(conversation)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise conflict("Idempotency-Key conflict", "idempotency_conflict") from None
    response.status_code = 201
    return await conversation_out(db, conversation)


@router.post("/models:generate", status_code=202, response_model=GenerationOut)
async def generate_model(
    body: ModelGenerateRequest,
    response: Response,
    db: DbDep,
    redis: RedisDep,
    principal: PublicWrite,
    idempotency_key: IdempotencyKey,
) -> GenerationOut:
    existing = await find_idempotent_generation(db, principal.user, idempotency_key)
    if existing:
        if (
            existing.request.get("description") != body.description.strip()
            or existing.request.get("mode", "auto") != "auto"
            or existing.request.get("assumption_policy") != body.assumption_policy
        ):
            raise conflict(
                "Idempotency-Key was already used with a different request", "idempotency_conflict"
            )
        response.status_code = 200
        return await generation_out(db, existing)
    title = (
        body.title.strip() if body.title and body.title.strip() else body.description.strip()[:80]
    )
    conversation = Conversation(owner_id=principal.user.id, title=title)
    db.add(conversation)
    await db.flush()
    await check_active_quota(db, principal.user, "generations")
    generation, created = await create_generation(
        db,
        redis,
        principal.user,
        conversation,
        body.description,
        idempotency_key,
        assumption_policy=body.assumption_policy,
        origin="public",
    )
    if not created:
        response.status_code = 200
    await kick_generation(generation.id)
    return await generation_out(db, generation)


@router.get("/conversations", response_model=ConversationPage)
async def list_conversations(db: DbDep, principal: PublicRead, page: Page) -> ConversationPage:
    condition = Conversation.owner_id == principal.user.id
    conversations = list(
        (
            await db.scalars(
                select(Conversation)
                .where(condition)
                .order_by(Conversation.updated_at.desc())
                .limit(page.limit)
                .offset(page.offset)
            )
        ).all()
    )
    total = await db.scalar(select(func.count(Conversation.id)).where(condition))
    return ConversationPage(
        items=[await conversation_out(db, item) for item in conversations],
        total=int(total or 0),
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationOut)
async def get_conversation(
    conversation_id: uuid.UUID, db: DbDep, principal: PublicRead
) -> ConversationOut:
    conversation = await owned_conversation(db, conversation_id, principal.user)
    return await conversation_out(db, conversation)


@router.get("/conversations/{conversation_id}/messages", response_model=MessagePage)
async def list_messages(
    conversation_id: uuid.UUID, db: DbDep, principal: PublicRead, page: Page
) -> MessagePage:
    conversation = await owned_conversation(db, conversation_id, principal.user)
    items = await conversation_messages(db, conversation, page.limit, page.offset)
    total = await db.scalar(
        select(func.count(Message.id)).where(Message.conversation_id == conversation.id)
    )
    return MessagePage(
        items=[MessageOut.model_validate(item.model_dump()) for item in items],
        total=int(total or 0),
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "/conversations/{conversation_id}/messages", status_code=202, response_model=GenerationOut
)
async def send_message(
    conversation_id: uuid.UUID,
    body: MessageCreate,
    response: Response,
    db: DbDep,
    redis: RedisDep,
    principal: PublicWrite,
    idempotency_key: IdempotencyKey,
) -> GenerationOut:
    conversation = await owned_conversation(db, conversation_id, principal.user)
    existing = await find_idempotent_generation(db, principal.user, idempotency_key)
    if existing is None:
        await check_active_quota(db, principal.user, "generations")
    generation, created = await create_generation(
        db,
        redis,
        principal.user,
        conversation,
        body.content,
        idempotency_key,
        mode=body.mode,
        assumption_policy=body.assumption_policy,
        origin="public",
    )
    if not created:
        response.status_code = 200
    await kick_generation(generation.id)
    return await generation_out(db, generation)


@router.get("/generations", response_model=GenerationPage)
async def list_generations(
    db: DbDep,
    principal: PublicRead,
    page: Page,
    conversation_id: uuid.UUID | None = None,
) -> GenerationPage:
    condition = Generation.owner_id == principal.user.id
    if conversation_id:
        await owned_conversation(db, conversation_id, principal.user)
        condition = condition & (Generation.conversation_id == conversation_id)
    generations = list(
        (
            await db.scalars(
                select(Generation)
                .where(condition)
                .order_by(Generation.created_at.desc())
                .limit(page.limit)
                .offset(page.offset)
            )
        ).all()
    )
    total = await db.scalar(select(func.count(Generation.id)).where(condition))
    return GenerationPage(
        items=[await generation_out(db, item) for item in generations],
        total=int(total or 0),
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/generations/{generation_id}", response_model=GenerationOut)
async def get_generation(
    generation_id: uuid.UUID, db: DbDep, principal: PublicRead
) -> GenerationOut:
    generation = await owned_generation(db, generation_id, principal.user)
    return await generation_out(db, generation)


@router.post("/generations/{generation_id}/retry", status_code=202, response_model=GenerationOut)
async def retry_failed_generation(
    generation_id: uuid.UUID,
    response: Response,
    db: DbDep,
    redis: RedisDep,
    principal: PublicWrite,
    idempotency_key: IdempotencyKey,
) -> GenerationOut:
    previous = await owned_generation(db, generation_id, principal.user)
    key = f"public-retry:{hashlib.sha256(idempotency_key.encode('ascii')).hexdigest()}"
    existing = await find_idempotent_generation(db, principal.user, key)
    if existing:
        if existing.retry_of_id != previous.id:
            raise conflict(
                "Idempotency-Key was already used with a different request", "idempotency_conflict"
            )
        response.status_code = 200
        return await generation_out(db, existing)
    await check_active_quota(db, principal.user, "generations")
    generation = await retry_generation(db, redis, principal.user, previous, idempotency_key=key)
    await kick_generation(generation.id)
    return await generation_out(db, generation)


@router.get("/models", response_model=ModelPage)
async def list_models(db: DbDep, principal: PublicRead, page: Page) -> ModelPage:
    condition = Model.owner_id == principal.user.id
    models = list(
        (
            await db.scalars(
                select(Model)
                .where(condition)
                .order_by(Model.updated_at.desc())
                .limit(page.limit)
                .offset(page.offset)
            )
        ).all()
    )
    items = []
    for model in models:
        version = await latest_version(db, model.id)
        if version:
            items.append(model_list_item(model, version))
    total = await db.scalar(select(func.count(Model.id)).where(condition))
    return ModelPage(items=items, total=int(total or 0), limit=page.limit, offset=page.offset)


@router.get("/models/{model_id}", response_model=ModelListItem)
async def get_model(model_id: uuid.UUID, db: DbDep, principal: PublicRead) -> ModelListItem:
    model = await owned_model(db, model_id, principal.user)
    version = await latest_version(db, model.id)
    if version is None:
        raise ConflictError("model has no versions")
    return model_list_item(model, version)


@router.get("/models/{model_id}/versions", response_model=VersionPage)
async def list_versions(
    model_id: uuid.UUID, db: DbDep, principal: PublicRead, page: Page
) -> VersionPage:
    model = await owned_model(db, model_id, principal.user)
    condition = ModelVersion.model_id == model.id
    versions = list(
        (
            await db.scalars(
                select(ModelVersion)
                .where(condition)
                .order_by(ModelVersion.version.desc())
                .limit(page.limit)
                .offset(page.offset)
            )
        ).all()
    )
    total = await db.scalar(select(func.count(ModelVersion.id)).where(condition))
    return VersionPage(
        items=[version_list_item(item) for item in versions],
        total=int(total or 0),
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/model-versions/{version_id}", response_model=ModelVersionDetail)
async def get_version(
    version_id: uuid.UUID, db: DbDep, principal: PublicRead
) -> ModelVersionDetail:
    return version_detail(await owned_version(db, version_id, principal.user))


@router.get("/model-versions/{version_id}/export")
async def export_version(
    version_id: uuid.UUID,
    db: DbDep,
    principal: PublicRead,
    format: Literal["json", "python", "vensim", "xmile"] = "json",
) -> Response:
    version = await owned_version(db, version_id, principal.user)
    if format == "json":
        content = json.dumps(version.document, ensure_ascii=False, indent=2)
        return _download(content, "model.json", "application/json; charset=utf-8")
    content = version.exports.get(format)
    if not isinstance(content, str):
        raise PublicApiError(409, "export_unavailable", f"{format} export is not available")
    filename, media_type = _EXPORTS[format]
    return _download(content, filename, media_type)


@router.post(
    "/model-versions/{version_id}/simulations", status_code=202, response_model=SimulationOut
)
async def run_simulation(
    version_id: uuid.UUID,
    body: SimulationCreate,
    response: Response,
    db: DbDep,
    redis: RedisDep,
    principal: PublicWrite,
    idempotency_key: IdempotencyKey,
) -> SimulationOut:
    version = await owned_version(db, version_id, principal.user)
    existing = await find_idempotent_simulation(db, principal.user, idempotency_key)
    if existing is None:
        await check_active_quota(db, principal.user, "simulations")
    simulation, created = await create_simulation(
        db,
        redis,
        principal.user,
        version,
        body.parameters.model_dump(mode="json"),
        idempotency_key,
    )
    if not created:
        response.status_code = 200
    await kick_simulation(simulation.id)
    return simulation_out(simulation)


@router.get("/simulations", response_model=SimulationPage)
async def list_simulations(
    db: DbDep,
    principal: PublicRead,
    page: Page,
    model_version_id: uuid.UUID | None = None,
) -> SimulationPage:
    condition = Simulation.owner_id == principal.user.id
    if model_version_id:
        await owned_version(db, model_version_id, principal.user)
        condition = condition & (Simulation.model_version_id == model_version_id)
    simulations = list(
        (
            await db.scalars(
                select(Simulation)
                .where(condition)
                .order_by(Simulation.created_at.desc())
                .limit(page.limit)
                .offset(page.offset)
            )
        ).all()
    )
    total = await db.scalar(select(func.count(Simulation.id)).where(condition))
    return SimulationPage(
        items=[simulation_out(item) for item in simulations],
        total=int(total or 0),
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/simulations/{simulation_id}", response_model=SimulationOut)
async def get_simulation(
    simulation_id: uuid.UUID, db: DbDep, principal: PublicRead
) -> SimulationOut:
    return simulation_out(await owned_simulation(db, simulation_id, principal.user))


@router.post("/simulations/{simulation_id}/retry", status_code=202, response_model=SimulationOut)
async def retry_failed_simulation(
    simulation_id: uuid.UUID,
    response: Response,
    db: DbDep,
    redis: RedisDep,
    principal: PublicWrite,
    idempotency_key: IdempotencyKey,
) -> SimulationOut:
    previous = await owned_simulation(db, simulation_id, principal.user)
    key = f"public-retry:{hashlib.sha256(idempotency_key.encode('ascii')).hexdigest()}"
    existing = await find_idempotent_simulation(db, principal.user, key)
    if existing:
        if existing.retry_of_id != previous.id:
            raise conflict(
                "Idempotency-Key was already used with a different request", "idempotency_conflict"
            )
        response.status_code = 200
        return await simulation_out(existing)
    await check_active_quota(db, principal.user, "simulations")
    simulation = await retry_simulation(db, redis, principal.user, previous, idempotency_key=key)
    await kick_simulation(simulation.id)
    return simulation_out(simulation)


@router.get("/simulations/{simulation_id}/export")
async def export_simulation(
    simulation_id: uuid.UUID,
    db: DbDep,
    principal: PublicRead,
    format: Literal["json", "csv"] = "json",
) -> Response:
    simulation = await owned_simulation(db, simulation_id, principal.user)
    if simulation.status != "done" or simulation.result is None:
        raise PublicApiError(409, "export_unavailable", "simulation result is not available")
    if format == "json":
        return _download(
            json.dumps(simulation.result, ensure_ascii=False, indent=2),
            "simulation.json",
            "application/json; charset=utf-8",
        )
    times = simulation.result.get("time")
    variables = simulation.result.get("variables")
    if not isinstance(times, list) or not isinstance(variables, dict):
        raise PublicApiError(409, "export_unavailable", "simulation has no tabular result")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    names = list(variables)
    writer.writerow(["time", *names])
    for index, timestamp in enumerate(times):
        row = [timestamp]
        for name in names:
            values = variables[name]
            if not isinstance(values, list) or index >= len(values):
                raise PublicApiError(
                    409, "export_unavailable", "simulation series are inconsistent"
                )
            row.append(values[index])
        writer.writerow(row)
    return _download(output.getvalue(), "simulation.csv", "text/csv; charset=utf-8")


async def _run_analysis(
    kind: Literal["facts", "equilibria"],
    body: AnalysisRequest,
    db: AsyncSession,
    principal: PublicPrincipal,
) -> AnalysisOut:
    version = await owned_version(db, body.model_version_id, principal.user)
    client = GeneratorClient()
    try:
        result = await client.analyze(kind, version.document)
    except GeneratorError as exc:
        if exc.status_code == 422:
            raise PublicApiError(
                422, "unsupported_capability", "this model does not support the requested analysis"
            ) from exc
        raise PublicApiError(
            503,
            "upstream_unavailable",
            "analysis service is temporarily unavailable",
            retryable=True,
        ) from exc
    finally:
        await client.close()
    if kind == "equilibria" and result.get("status") == "unsupported":
        raise PublicApiError(
            422,
            "unsupported_capability",
            "this model contains capabilities unsupported by equilibrium analysis",
        )
    return AnalysisOut(kind=kind, model_version_id=version.id, result=result)


@router.post("/analysis/facts", response_model=AnalysisOut)
async def analyze_facts(
    body: AnalysisRequest,
    db: DbDep,
    principal: PublicAnalysis,
    idempotency_key: IdempotencyKey,
) -> AnalysisOut:
    return await _run_analysis("facts", body, db, principal)


@router.post("/analysis/equilibria", response_model=AnalysisOut)
async def analyze_equilibria(
    body: AnalysisRequest,
    db: DbDep,
    principal: PublicAnalysis,
    idempotency_key: IdempotencyKey,
) -> AnalysisOut:
    return await _run_analysis("equilibria", body, db, principal)
