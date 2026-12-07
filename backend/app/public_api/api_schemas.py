import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..generations.schemas import SimulationParametersInput
from ..models.schemas import ModelListItem, ModelVersionListItem


class PublicModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Pagination(PublicModel):
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class ConversationCreate(PublicModel):
    title: str | None = Field(default=None, max_length=200)


class ConversationOut(PublicModel):
    id: uuid.UUID
    title: str
    latest_model_id: uuid.UUID | None = None
    latest_version_id: uuid.UUID | None = None
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ConversationPage(PublicModel):
    items: list[ConversationOut]
    total: int
    limit: int
    offset: int


class MessageOut(PublicModel):
    id: uuid.UUID
    role: str
    content: str
    status: str
    generation_id: uuid.UUID | None = None
    model_version_id: uuid.UUID | None = None
    created_at: datetime


class MessagePage(PublicModel):
    items: list[MessageOut]
    total: int
    limit: int
    offset: int


class ModelGenerateRequest(PublicModel):
    description: str = Field(min_length=1, max_length=20000)
    assumption_policy: Literal["allow_inferred", "require_explicit"] = "allow_inferred"
    title: str | None = Field(default=None, max_length=200)

    @field_validator("description")
    @classmethod
    def nonblank_description(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("description must not be blank")
        return value


class MessageCreate(PublicModel):
    content: str = Field(min_length=1, max_length=20000)
    mode: Literal["auto", "answer", "update"] = "auto"
    assumption_policy: Literal["allow_inferred", "require_explicit"] = "allow_inferred"

    @field_validator("content")
    @classmethod
    def nonblank_content(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("content must not be blank")
        return value


class GenerationUsage(PublicModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    reasoning_tokens: int | None = None
    cost: float | None = None
    model: str | None = None
    upstream_provider: str | None = None


class GenerationResult(PublicModel):
    kind: Literal["answer", "clarification", "model"]
    assistant_text: str
    model_id: uuid.UUID | None = None
    model_version_id: uuid.UUID | None = None
    version: int | None = None
    canonical_model_url: str | None = None


class GenerationOut(PublicModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    user_message_id: uuid.UUID
    assistant_message_id: uuid.UUID
    retry_of_id: uuid.UUID | None
    status: str
    stage: str | None
    attempt: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    result: GenerationResult | None = None
    usage: GenerationUsage | None = None
    error: str | None
    status_url: str


class GenerationPage(PublicModel):
    items: list[GenerationOut]
    total: int
    limit: int
    offset: int


class ModelPage(PublicModel):
    items: list[ModelListItem]
    total: int
    limit: int
    offset: int


class VersionPage(PublicModel):
    items: list[ModelVersionListItem]
    total: int
    limit: int
    offset: int


class SimulationCreate(PublicModel):
    parameters: SimulationParametersInput = Field(default_factory=SimulationParametersInput)


class SimulationOut(PublicModel):
    id: uuid.UUID
    model_version_id: uuid.UUID
    retry_of_id: uuid.UUID | None
    status: str
    stage: str | None
    parameters: dict
    result: dict | None
    requested_engine: str | None
    engine: str | None
    requested_method: str | None
    integration_method: str | None
    fallback_reason: str | None
    error: str | None
    attempt: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    status_url: str


class SimulationPage(PublicModel):
    items: list[SimulationOut]
    total: int
    limit: int
    offset: int


class AnalysisRequest(PublicModel):
    model_version_id: uuid.UUID


class AnalysisOut(PublicModel):
    kind: Literal["facts", "equilibria"]
    model_version_id: uuid.UUID
    result: dict


class AccountLimits(PublicModel):
    post_per_minute: int
    get_per_minute: int
    active_generations: int
    active_simulations: int
    generation_per_hour: int
    simulation_per_hour: int
    current_active_generations: int
    current_active_simulations: int


class AccountOut(PublicModel):
    id: uuid.UUID
    email: str
    scopes: list[str]
    limits: AccountLimits
