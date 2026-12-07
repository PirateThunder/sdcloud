import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient

from pipeline.conversation import respond_to_message
from pipeline.model_analysis import model_facts
from pipeline.pattern_library import get_pattern
from pipeline.schemas import ConversationRequest
from service.analysis import router as analysis_router
from service.auth import verify_api_key
from tests.test_conversation import ConversationLLM


async def test_answer_mode_overrides_an_incorrect_update_decision():
    llm = ConversationLLM("update", "Here is the answer, without changing the model.")
    response = await respond_to_message(
        ConversationRequest(
            description="What are the model parameters?",
            base_model=get_pattern("predator_prey").document,
            mode="answer",
        ),
        llm,
    )
    assert response.kind == "answer"
    assert response.model is None
    assert llm.calls == ["message"]
    assert "Обязательный режим обработки: answer" in llm.prompts["message"]


async def test_update_mode_overrides_an_incorrect_answer_decision():
    base = get_pattern("predator_prey").document
    llm = ConversationLLM("answer", "Creating a new version with the requested change.")
    response = await respond_to_message(
        ConversationRequest(
            description="Set prey growth to 0.2",
            base_model=base,
            mode="update",
        ),
        llm,
        max_repairs=0,
    )
    assert response.kind == "model"
    assert response.model is not None
    assert response.model.model_hash() != base.model_hash()
    assert llm.calls == ["message", "brief", "variables", "equations"]
    assert "Обязательный режим обработки: update" in llm.prompts["message"]


def test_update_mode_requires_base_model():
    with pytest.raises(ValueError, match="update mode requires a base model"):
        ConversationRequest(description="Set rho=14", mode="update")


async def test_internal_analysis_routes_use_canonical_ast():
    app = FastAPI()
    app.include_router(analysis_router, prefix="/api/v1", dependencies=[Depends(verify_api_key)])
    app.dependency_overrides[verify_api_key] = lambda: None
    document = get_pattern("predator_prey").document
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post(
            "/api/v1/analysis/facts", json={"model": document.model_dump(mode="json")}
        )
    assert response.status_code == 200, response.text
    assert response.json()["kind"] == "facts"
    assert response.json()["result"]["model_hash"] == model_facts(document)["model_hash"]
    assert response.json()["result"]["is_simulation"] is False
