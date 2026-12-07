import uuid

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.database import SessionFactory
from app.generations.models import Generation
from app.generations.tasks import execute_generation
from app.models.models import ModelVersion
from app.public_api.models import ApiKey
from app.public_api.resources import usage_out
from app.public_api.service import hash_key
from app.simulations.models import Simulation
from app.simulations.tasks import execute_simulation
from tests.helpers import FakeCore, login, model_document


@pytest.fixture(autouse=True)
def no_public_queue_kicks(monkeypatch):
    async def no_kick(resource_id):
        return None

    monkeypatch.setattr("app.public_api.router.kick_generation", no_kick)
    monkeypatch.setattr("app.public_api.router.kick_simulation", no_kick)


async def public_key(client, email="api@example.com", scopes=None):
    jwt = await login(client, email)
    created = await client.post(
        "/api/v1/api-keys",
        json={"name": "Contract test", "scopes": scopes or ["read", "write"]},
        headers=jwt,
    )
    assert created.status_code == 201, created.text
    body = created.json()
    return body["key"], {"X-API-Key": body["key"]}, jwt, body


async def generate(client, headers, description="Create a population model", key="generate-key-1"):
    response = await client.post(
        "/public/v1/models:generate",
        json={"description": description},
        headers={**headers, "Idempotency-Key": key},
    )
    assert response.status_code == 202, response.text
    return response.json()


async def test_key_lifecycle_scopes_hash_and_public_schema(client):
    raw, headers, jwt, metadata = await public_key(client)
    assert raw.startswith("sd_") and len(raw) == 35
    assert metadata["key"] == raw
    listed = await client.get("/api/v1/api-keys", headers=jwt)
    assert listed.status_code == 200
    assert "key" not in listed.json()[0]
    assert listed.json()[0]["prefix"] == raw[:12]
    async with SessionFactory() as db:
        stored = await db.scalar(select(ApiKey))
        assert stored.key_hash == hash_key(raw)
        assert raw not in str(stored.__dict__)

    assert (await client.get("/public/v1/me")).status_code == 401
    assert (await client.get("/public/v1/me", headers=jwt)).status_code == 401
    me = await client.get("/public/v1/me", headers=headers)
    assert me.status_code == 200, me.text
    assert me.json()["email"] == "api@example.com"
    assert me.json()["limits"]["active_generations"] == 2

    _, readonly, _, _ = await public_key(client, "read@example.com", ["read"])
    denied = await client.post(
        "/public/v1/models:generate",
        json={"description": "A model"},
        headers={**readonly, "Idempotency-Key": "readonly-key-1"},
    )
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "forbidden"
    missing_idempotency = await client.post(
        "/public/v1/models:generate", json={"description": "A model"}, headers=headers
    )
    assert missing_idempotency.status_code == 400
    assert missing_idempotency.json()["error"]["code"] == "bad_request"

    schema = await client.get("/public/v1/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    assert "/me" in paths and "/models:generate" in paths
    assert len(paths) == 20
    assert "/analysis/facts" in paths and "/analysis/equilibria" in paths
    assert not any("/api/v1" in path or "api-keys" in path for path in paths)
    assert "APIKeyHeader" in schema.json()["components"]["securitySchemes"]
    docs = await client.get("/public/v1/docs")
    assert docs.status_code == 200 and "Scalar" in docs.text

    revoked = await client.delete(f"/api/v1/api-keys/{metadata['id']}", headers=jwt)
    assert revoked.status_code == 204
    assert (await client.get("/public/v1/me", headers=headers)).status_code == 401


async def test_public_end_to_end_modes_idempotency_exports_and_analysis(client, monkeypatch):
    raw, headers, jwt, _ = await public_key(client, "workflow-public@example.com")
    created = await generate(client, headers)
    generation_id = created["id"]
    assert created["status_url"] == f"/public/v1/generations/{generation_id}"
    assert created["result"] is None
    assert "generator_job_id" not in created

    replay = await client.post(
        "/public/v1/models:generate",
        json={"description": "Create a population model"},
        headers={**headers, "Idempotency-Key": "generate-key-1"},
    )
    assert replay.status_code == 200 and replay.json()["id"] == generation_id
    conflict = await client.post(
        "/public/v1/models:generate",
        json={"description": "Different model"},
        headers={**headers, "Idempotency-Key": "generate-key-1"},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"
    async with SessionFactory() as db:
        assert await db.scalar(select(func.count(Generation.id))) == 1
        await execute_generation(uuid.UUID(generation_id), db=db, client=FakeCore())

    finished = await client.get(f"/public/v1/generations/{generation_id}", headers=headers)
    assert finished.status_code == 200, finished.text
    result = finished.json()["result"]
    assert result["kind"] == "model"
    version_id = result["model_version_id"]
    model_id = result["model_id"]
    assert result["version"] == 1
    assert result["canonical_model_url"].endswith(version_id)
    assert "cost" not in (finished.json()["usage"] or {})
    assert "reasoning" not in (finished.json()["usage"] or {})

    conversation_id = created["conversation_id"]
    answer = await client.post(
        f"/public/v1/conversations/{conversation_id}/messages",
        json={"content": "What is the growth rate?", "mode": "answer"},
        headers={**headers, "Idempotency-Key": "answer-key-1"},
    )
    assert answer.status_code == 202, answer.text
    answer_core = FakeCore(
        response={"kind": "answer", "assistant_text": "Growth is 0.1/year", "model": None}
    )
    async with SessionFactory() as db:
        await execute_generation(uuid.UUID(answer.json()["id"]), db=db, client=answer_core)
        assert len(list((await db.scalars(select(ModelVersion))).all())) == 1
    assert answer_core.chat_payloads[0]["mode"] == "answer"
    answered = await client.get(f"/public/v1/generations/{answer.json()['id']}", headers=headers)
    assert answered.json()["result"]["kind"] == "answer"
    assert answered.json()["result"]["model_version_id"] is None

    updated_document = model_document()
    updated_document["variables"][2]["expression"]["value"] = 0.2
    update = await client.post(
        f"/public/v1/conversations/{conversation_id}/messages",
        json={"content": "Set growth_rate to 0.2", "mode": "update"},
        headers={**headers, "Idempotency-Key": "update-key-1"},
    )
    assert update.status_code == 202, update.text
    async with SessionFactory() as db:
        await execute_generation(
            uuid.UUID(update.json()["id"]), db=db, client=FakeCore(updated_document)
        )
        assert len(list((await db.scalars(select(ModelVersion))).all())) == 2
    updated = await client.get(f"/public/v1/generations/{update.json()['id']}", headers=headers)
    assert updated.json()["result"]["version"] == 2
    latest_version_id = updated.json()["result"]["model_version_id"]
    detail = await client.get(f"/public/v1/model-versions/{latest_version_id}", headers=headers)
    assert detail.json()["document"]["variables"][2]["expression"]["value"] == 0.2

    for export_format in ("json", "python", "vensim", "xmile"):
        exported = await client.get(
            f"/public/v1/model-versions/{latest_version_id}/export?format={export_format}",
            headers=headers,
        )
        assert exported.status_code == 200, exported.text
        assert exported.headers["x-content-type-options"] == "nosniff"
        assert "attachment" in exported.headers["content-disposition"]

    simulation = await client.post(
        f"/public/v1/model-versions/{latest_version_id}/simulations",
        json={"parameters": {"final_time": 1, "time_step": 0.25}},
        headers={**headers, "Idempotency-Key": "simulation-key-1"},
    )
    assert simulation.status_code == 202, simulation.text
    simulation_id = simulation.json()["id"]
    core = FakeCore(updated_document)
    async with SessionFactory() as db:
        await execute_simulation(uuid.UUID(simulation_id), db=db, client=core)
    simulated = await client.get(f"/public/v1/simulations/{simulation_id}", headers=headers)
    assert simulated.json()["status"] == "done", simulated.text
    assert len(simulated.json()["result"]["variables"]["population"]) == 5
    csv_export = await client.get(
        f"/public/v1/simulations/{simulation_id}/export?format=csv", headers=headers
    )
    assert csv_export.status_code == 200
    assert csv_export.text.splitlines()[0] == "time,population,growth,growth_rate"
    assert len(csv_export.text.splitlines()) == 6
    json_export = await client.get(
        f"/public/v1/simulations/{simulation_id}/export?format=json", headers=headers
    )
    assert json_export.json()["schema_version"] == "2.0"

    class AnalysisClient:
        async def analyze(self, kind, document):
            assert document["id"] == "population_model"
            return {"model_hash": "verified", "status": "ok" if kind == "equilibria" else None}

        async def close(self):
            return None

    monkeypatch.setattr("app.public_api.router.GeneratorClient", AnalysisClient)
    for kind in ("facts", "equilibria"):
        analysis = await client.post(
            f"/public/v1/analysis/{kind}",
            json={"model_version_id": latest_version_id},
            headers={**headers, "Idempotency-Key": f"analysis-{kind}-key"},
        )
        assert analysis.status_code == 200, analysis.text
        assert analysis.json()["result"]["model_hash"] == "verified"

    class UnsupportedAnalysisClient(AnalysisClient):
        async def analyze(self, kind, document):
            return {"status": "unsupported", "reason": "unsupported capabilities: subscripts"}

    monkeypatch.setattr("app.public_api.router.GeneratorClient", UnsupportedAnalysisClient)
    unsupported = await client.post(
        "/public/v1/analysis/equilibria",
        json={"model_version_id": latest_version_id},
        headers={**headers, "Idempotency-Key": "analysis-unsupported-key"},
    )
    assert unsupported.status_code == 422
    assert unsupported.json()["error"]["code"] == "unsupported_capability"

    models = await client.get("/public/v1/models", headers=headers)
    assert models.json()["total"] == 1
    assert models.json()["items"][0]["id"] == model_id
    versions = await client.get(f"/public/v1/models/{model_id}/versions", headers=headers)
    assert versions.json()["total"] == 2
    messages = await client.get(
        f"/public/v1/conversations/{conversation_id}/messages", headers=headers
    )
    assert messages.json()["total"] == 6
    generations = await client.get("/public/v1/generations", headers=headers)
    assert generations.json()["total"] == 3
    simulations = await client.get("/public/v1/simulations", headers=headers)
    assert simulations.json()["total"] == 1

    _, other, _, _ = await public_key(client, "other-public@example.com")
    assert (await client.get(f"/public/v1/models/{model_id}", headers=other)).status_code == 404
    assert (
        await client.get(f"/public/v1/simulations/{simulation_id}", headers=other)
    ).status_code == 404
    assert raw


async def test_public_retry_idempotency_active_quota_and_rate_limit(client):
    _, headers, _, _ = await public_key(client, "retry-public@example.com")
    first = await generate(client, headers)
    second = await generate(client, headers, "Second model", "generate-key-2")
    third = await client.post(
        "/public/v1/models:generate",
        json={"description": "Third model"},
        headers={**headers, "Idempotency-Key": "generate-key-3"},
    )
    assert third.status_code == 429 and third.headers["retry-after"]
    replay = await client.post(
        "/public/v1/models:generate",
        json={"description": "Second model"},
        headers={**headers, "Idempotency-Key": "generate-key-2"},
    )
    assert replay.status_code == 200 and replay.json()["id"] == second["id"]
    async with SessionFactory() as db:
        generation = await db.get(Generation, uuid.UUID(first["id"]))
        generation.status = "error"
        generation.error = "safe failure"
        await db.commit()
    retry = await client.post(
        f"/public/v1/generations/{first['id']}/retry",
        headers={**headers, "Idempotency-Key": "retry-key-1"},
    )
    assert retry.status_code == 202, retry.text
    assert retry.json()["retry_of_id"] == first["id"]
    retry_replay = await client.post(
        f"/public/v1/generations/{first['id']}/retry",
        headers={**headers, "Idempotency-Key": "retry-key-1"},
    )
    assert retry_replay.status_code == 200
    assert retry_replay.json()["id"] == retry.json()["id"]
    assert (await client.get("/public/v1/me", headers=headers)).status_code == 200

    settings = get_settings()
    original = settings.public_get_per_minute
    settings.public_get_per_minute = 1
    try:
        limited = await client.get("/public/v1/me", headers=headers)
        assert limited.status_code == 429
        assert limited.headers["retry-after"]
        assert limited.json()["error"]["retryable"] is True
    finally:
        settings.public_get_per_minute = original


async def test_public_update_requires_a_model_and_conversation_replays(client):
    _, headers, _, _ = await public_key(client, "empty-public@example.com")
    conversation = await client.post(
        "/public/v1/conversations",
        json={"title": "Empty"},
        headers={**headers, "Idempotency-Key": "conversation-key-1"},
    )
    assert conversation.status_code == 201, conversation.text
    replay = await client.post(
        "/public/v1/conversations",
        json={"title": "Empty"},
        headers={**headers, "Idempotency-Key": "conversation-key-1"},
    )
    assert replay.status_code == 200 and replay.json()["id"] == conversation.json()["id"]
    update = await client.post(
        f"/public/v1/conversations/{conversation.json()['id']}/messages",
        json={"content": "Set rho=14", "mode": "update"},
        headers={**headers, "Idempotency-Key": "empty-update-key"},
    )
    assert update.status_code == 409
    assert "requires an existing model" in update.json()["error"]["message"]
    async with SessionFactory() as db:
        assert await db.scalar(select(func.count(Simulation.id))) == 0
        assert await db.scalar(select(func.count(Generation.id))) == 0


def test_public_usage_aggregates_known_fields_without_reasoning_or_call_details():
    usage = usage_out(
        {
            "totals": {
                "prompt_tokens": 120,
                "completion_tokens": 30,
                "total_tokens": 150,
                "reasoning_tokens": 12,
            },
            "calls": [
                {
                    "model": "qwen/test",
                    "upstream_provider": "fixture",
                    "request_id": "private-request-id",
                    "reasoning": "must not escape",
                }
            ],
        }
    )
    assert usage is not None
    assert usage.prompt_tokens == 120
    assert usage.reasoning_tokens == 12
    assert usage.model == "qwen/test"
    assert usage.upstream_provider == "fixture"
    assert usage.cost is None
    assert "must not escape" not in usage.model_dump_json()
    assert "private-request-id" not in usage.model_dump_json()
    assert usage_out({"totals": {"prompt_tokens": float("nan")}}) is None


async def test_worker_enforces_answer_and_update_result_contract(client):
    _, headers, _, _ = await public_key(client, "mode-guard@example.com")
    created = await generate(client, headers)
    async with SessionFactory() as db:
        await execute_generation(uuid.UUID(created["id"]), db=db, client=FakeCore())
    answer = await client.post(
        f"/public/v1/conversations/{created['conversation_id']}/messages",
        json={"content": "Explain the model", "mode": "answer"},
        headers={**headers, "Idempotency-Key": "guarded-answer-key"},
    )
    async with SessionFactory() as db:
        await execute_generation(uuid.UUID(answer.json()["id"]), db=db, client=FakeCore())
        assert (await db.get(Generation, uuid.UUID(answer.json()["id"]))).status == "error"
        assert len(list((await db.scalars(select(ModelVersion))).all())) == 1
    update = await client.post(
        f"/public/v1/conversations/{created['conversation_id']}/messages",
        json={"content": "Set growth_rate=0.2", "mode": "update"},
        headers={**headers, "Idempotency-Key": "guarded-update-key"},
    )
    answer_instead = FakeCore(
        response={"kind": "answer", "assistant_text": "No new model", "model": None}
    )
    async with SessionFactory() as db:
        await execute_generation(uuid.UUID(update.json()["id"]), db=db, client=answer_instead)
        assert (await db.get(Generation, uuid.UUID(update.json()["id"]))).status == "error"
        assert len(list((await db.scalars(select(ModelVersion))).all())) == 1


async def test_public_input_validation_rejects_blank_and_nonfinite_values(client):
    _, headers, jwt, _ = await public_key(client, "validation-public@example.com")
    empty_scopes = await client.post(
        "/api/v1/api-keys", json={"name": "Invalid", "scopes": []}, headers=jwt
    )
    assert empty_scopes.status_code == 422
    blank = await client.post(
        "/public/v1/models:generate",
        json={"description": "   "},
        headers={**headers, "Idempotency-Key": "blank-request-key"},
    )
    assert blank.status_code == 422
    assert blank.json()["error"]["code"] == "invalid_params"
    nonfinite = await client.post(
        f"/public/v1/model-versions/{uuid.uuid4()}/simulations",
        content='{"parameters":{"parameters":{"rho":NaN}}}',
        headers={
            **headers,
            "Idempotency-Key": "nonfinite-request-key",
            "Content-Type": "application/json",
        },
    )
    assert nonfinite.status_code == 422
    assert nonfinite.json()["error"]["code"] == "invalid_params"
    assert "stack" not in nonfinite.text.lower()
