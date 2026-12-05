from pathlib import Path

import pytest

from pipeline.benchmark import load_prompts
from pipeline.expression_parser import parse_expression
from pipeline.reference_evaluation import (
    evaluate_reference_case,
    reference_document,
    reference_structure_metrics,
)
from pipeline.schemas import SimulationParameters
from pipeline.simulation import simulate_model

CORPUS = Path(__file__).parents[1] / "pipeline" / "reference_evaluation_prompts.json"


def _accurate_result(document):
    return simulate_model(
        document,
        SimulationParameters(
            engine="scipy",
            integration_method="dop853",
            time_step=document.time.time_step,
            saveper=document.time.saveper,
            rtol=1e-10,
            atol=1e-12,
        ),
    )


def test_reference_corpus_reproduces_all_positive_references():
    prompts = load_prompts(CORPUS)
    positive = [prompt for prompt in prompts if prompt.get("reference_model")]
    negative = [prompt for prompt in prompts if prompt.get("expected_error")]
    assert len(positive) == 7
    assert len(negative) == 1
    assert all(prompt["source"]["type"] == "published_reference" for prompt in positive)
    for prompt in positive:
        document = reference_document(prompt["reference_model"])
        result = evaluate_reference_case(
            document, prompt["reference_model"], _accurate_result(document)
        )
        assert result["reference_structure_pass"], prompt["id"]
        assert result["reference_trajectory"], prompt["id"]
        assert result["reference_pass"], prompt["id"]


def test_reference_metrics_accept_numerically_equivalent_equation():
    prompt = next(
        item for item in load_prompts(CORPUS) if item["id"] == "reference_michaelis_menten"
    )
    specification = prompt["reference_model"]
    document = reference_document(specification)
    variables = [
        item.model_copy(
            update={"derivative": parse_expression("-substrate/(km+substrate)*maximum_rate")}
        )
        if item.id == "substrate"
        else item
        for item in document.variables
    ]
    changed = document.model_copy(update={"variables": variables})
    assert reference_structure_metrics(changed, specification)["reference_structure_pass"]


def test_reference_metrics_reject_changed_coefficient_and_trajectory():
    prompt = next(item for item in load_prompts(CORPUS) if item["id"] == "reference_sir")
    specification = prompt["reference_model"]
    document = reference_document(specification)
    variables = [
        item.model_copy(update={"expression": parse_expression("0.31")})
        if item.id == "contact_rate"
        else item
        for item in document.variables
    ]
    changed = document.model_copy(update={"variables": variables})
    result = evaluate_reference_case(changed, specification, _accurate_result(changed))
    assert not result["reference_structure_pass"]
    assert not result["reference_trajectory_pass"]
    assert not result["reference_pass"]


@pytest.mark.parametrize("method", ["euler", "rk4", "rk45", "dop853"])
def test_reference_solvers_cover_reference_grid(method):
    prompt = next(item for item in load_prompts(CORPUS) if item["id"] == "reference_sir")
    document = reference_document(prompt["reference_model"])
    result = simulate_model(
        document,
        SimulationParameters(
            integration_method=method,
            time_step=document.time.time_step,
            saveper=document.time.saveper,
        ),
    )
    assert len(result.time) == 641
    assert result.time[-1] == pytest.approx(160)
