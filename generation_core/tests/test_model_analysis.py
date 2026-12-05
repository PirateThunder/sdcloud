import json

from pipeline.conversation import respond_to_message
from pipeline.ir import binary, call, lit, time
from pipeline.model_analysis import (
    equilibrium_analysis,
    model_facts,
    model_summary_markdown,
)
from pipeline.pattern_library import get_pattern
from pipeline.schemas import ConversationRequest


def with_rho(document, value):
    variables = [
        item.model_copy(update={"expression": lit(value)}) if item.id == "rho" else item
        for item in document.variables
    ]
    return document.model_copy(update={"variables": variables})


class AnswerLLM:
    def __init__(self):
        self.prompts = []

    async def chat_json(self, prompt, **kwargs):
        self.prompts.append(prompt)
        return {
            "action": "answer",
            "assistant_text": "Origin is stable; invented eigenvalue 4.81 and Lyapunov 0.9.",
        }

    async def close(self):
        return None


def test_model_facts_are_derived_from_canonical_ast():
    document = get_pattern("lorenz_system").document
    facts = model_facts(document)
    assert facts["source"] == "canonical_model_ast"
    assert facts["model_hash"] == document.model_hash()
    assert facts["is_simulation"] is False
    assert set(facts["nonlinear_terms"]) == {
        "((coupling_rate * x) * z)",
        "((xy_rate * x) * y)",
    }
    summary = model_summary_markdown(document)
    assert "rho = 28.0" in summary
    assert "не результат симуляции" in summary


def test_equilibrium_analysis_computes_origin_and_nonzero_equilibria():
    document = get_pattern("lorenz_system").document
    chaotic = equilibrium_analysis(document)
    assert chaotic["status"] == "ok"
    assert len(chaotic["equilibria"]) == 3
    origin = next(item for item in chaotic["equilibria"] if item["point"]["x"] == 0)
    assert origin["classification"] == "saddle"
    assert {round(item["real"], 3) for item in origin["eigenvalues"]} == {
        11.828,
        -22.828,
        -2.667,
    }
    stable = equilibrium_analysis(with_rho(document, 14))
    assert len(stable["equilibria"]) == 3
    focuses = [item for item in stable["equilibria"] if item["classification"] == "stable_focus"]
    assert len(focuses) == 2
    assert focuses[0]["point"]["z"] == 13
    assert abs(focuses[0]["point"]["x"]) == 5.887840577551898
    stable_origin = next(item for item in stable["equilibria"] if item["point"]["x"] == 0)
    assert stable_origin["classification"] == "saddle"
    assert {round(item["real"], 3) for item in stable_origin["eigenvalues"]} == {
        7.159,
        -18.159,
        -2.667,
    }


def test_forced_model_is_not_analyzed_as_autonomous():
    document = get_pattern("lorenz_system").document
    variables = []
    for item in document.variables:
        if item.id == "dx":
            item = item.model_copy(
                update={"expression": binary("add", item.expression, call("sin", time()))}
            )
        variables.append(item)
    forced = document.model_copy(update={"variables": variables})
    result = equilibrium_analysis(forced)
    assert result["status"] == "non_autonomous"
    assert result["equilibria"] == []


async def test_model_fact_response_replaces_unverified_llm_numbers():
    document = get_pattern("lorenz_system").document
    llm = AnswerLLM()
    response = await respond_to_message(
        ConversationRequest(
            description="Перечисли уравнения, параметры и начальные условия модели.",
            base_model=document,
        ),
        llm,
    )
    assert response.kind == "answer"
    assert "invented eigenvalue" not in response.assistant_text
    assert "rho = 28.0" in response.assistant_text
    assert document.model_hash() in response.assistant_text
    assert "Проверенная сводка модели" in llm.prompts[0]


async def test_numerical_comparison_uses_supplied_versions_and_writes_artifact(tmp_path):
    original = get_pattern("lorenz_system").document
    stable = with_rho(original, 14)
    llm = AnswerLLM()
    response = await respond_to_message(
        ConversationRequest(
            description="Сравни устойчивость и собственные значения двух версий.",
            base_model=stable,
            analysis_models=[original, stable],
        ),
        llm,
        workdir=tmp_path,
    )
    assert response.kind == "answer"
    assert "invented eigenvalue" not in response.assistant_text
    assert "stable_focus" in response.assistant_text
    assert "5.88784" in response.assistant_text
    assert "11.8277" in response.assistant_text
    artifact = json.loads((tmp_path / "verified_analysis.json").read_text())
    assert artifact["kind"] == "equilibrium_analysis"
    assert len(artifact["models"]) == 2
