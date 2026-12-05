from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .benchmark import run_benchmark
from .evaluation import DEFAULT_COMPARISONS, compare_report_sets
from .llm import LLMClient

ABLATION_ARMS = ("direct", "typed_no_repair", "full")
PROTOCOL_PATH = Path(__file__).with_name("evaluation_protocol.json")
REFERENCE_ARMS = (
    "direct",
    "direct_bounded_repair",
    "typed_no_patterns_no_repair",
    "typed_no_patterns_repair",
    "pattern_only",
    "full_hybrid",
)
REFERENCE_COMPARISONS = (
    ("direct", "direct_bounded_repair"),
    ("direct", "typed_no_patterns_no_repair"),
    ("typed_no_patterns_no_repair", "typed_no_patterns_repair"),
    ("pattern_only", "full_hybrid"),
    ("typed_no_patterns_repair", "full_hybrid"),
)
REFERENCE_PROTOCOL_PATH = Path(__file__).with_name("reference_evaluation_protocol.json")


async def run_ablation(
    llm: LLMClient,
    *,
    runs: int = 1,
    prompt_ids: list[str] | None = None,
    prompts_path: Path | None = None,
    artifacts_dir: Path | None = None,
    max_repairs: int = 2,
    concurrency: int = 1,
    corpus_role: str = "regression",
    bootstrap_samples: int = 10_000,
    seed: int = 2026,
    protocol_path: Path = PROTOCOL_PATH,
    arms: tuple[str, ...] = ABLATION_ARMS,
    comparison_pairs: tuple[tuple[str, str], ...] = DEFAULT_COMPARISONS,
    metrics: tuple[str, ...] = ("executable", "semantic", "behavior"),
    arm_definitions: dict[str, str] | None = None,
) -> dict[str, Any]:
    protocol_bytes = protocol_path.read_bytes()
    protocol = json.loads(protocol_bytes)
    protocol_sha256 = hashlib.sha256(protocol_bytes).hexdigest()
    reports = {}
    for arm in arms:
        report = await run_benchmark(
            llm,
            runs=runs,
            prompt_ids=prompt_ids,
            prompts_path=prompts_path,
            artifacts_dir=artifacts_dir / arm if artifacts_dir is not None else None,
            max_repairs=max_repairs,
            concurrency=concurrency,
            generation_mode=arm,
            corpus_role=corpus_role,
        )
        report["provider"] = getattr(llm, "provider_name", type(llm).__name__)
        report["model"] = getattr(llm, "model", None)
        report["protocol_sha256"] = protocol_sha256
        report["llm_settings"] = {
            field: getattr(llm, field, None)
            for field in (
                "structured_output",
                "component_structured_output",
                "pattern_shortcut",
                "allow_unstructured_fallback",
                "max_tokens",
                "request_retries",
                "seed",
                "provider_options",
            )
        }
        reports[arm] = report
    first = reports[arms[0]]
    actual = {
        "max_repairs": max_repairs,
        "bootstrap_samples": bootstrap_samples,
        "seed": seed,
        "inference_seed_base": getattr(llm, "seed", None),
    }
    expected = {
        "max_repairs": protocol["max_repairs"],
        "bootstrap_samples": protocol["interval"]["samples"],
        "seed": protocol["interval"]["seed"],
        "inference_seed_base": protocol["inference_seed"]["base"],
    }
    if protocol.get("kind") == "reference_based_generation_evaluation":
        actual["corpus_role"] = corpus_role
        expected["corpus_role"] = protocol["confirmatory_corpus_role"]
    return {
        "schema_version": "1.0",
        "kind": "llm_ablation",
        "created_at": datetime.now(UTC).isoformat(),
        "protocol": {
            **protocol,
            "corpus_role": corpus_role,
            "arm_definitions": arm_definitions or protocol.get("arm_definitions") or {
                "direct": "One JSON response; no ModelBrief, typed plan, pattern library, RAG or repair.",
                "typed_no_repair": "Current typed/pattern pipeline with repair budget zero.",
                "full": "The same pipeline with a bounded repair budget.",
                "shared": "Bounded AST, canonical normalization, validation, smoke simulation and metrics.",
            },
        },
        "protocol_sha256": protocol_sha256,
        "protocol_deviations": [
            {"field": field, "expected": expected[field], "actual": actual[field]}
            for field in actual
            if actual[field] != expected[field]
        ],
        "provider": first["provider"],
        "model": first["model"],
        "llm_settings": first["llm_settings"],
        "corpus_sha256": first["corpus_sha256"],
        "pipeline_sha256": first["pipeline_sha256"],
        "runs_per_prompt": runs,
        "max_repairs": max_repairs,
        "concurrency": concurrency,
        "arms": reports,
        "comparisons": compare_report_sets(
            reports,
            metrics=metrics,
            bootstrap_samples=bootstrap_samples,
            seed=seed,
            comparison_pairs=comparison_pairs,
        ),
    }


async def run_reference_ablation(
    llm: LLMClient,
    *,
    runs: int = 1,
    prompt_ids: list[str] | None = None,
    prompts_path: Path | None = None,
    artifacts_dir: Path | None = None,
    max_repairs: int = 2,
    concurrency: int = 1,
    corpus_role: str = "regression",
    bootstrap_samples: int = 10_000,
    seed: int = 2026,
) -> dict[str, Any]:
    return await run_ablation(
        llm,
        runs=runs,
        prompt_ids=prompt_ids,
        prompts_path=prompts_path,
        artifacts_dir=artifacts_dir,
        max_repairs=max_repairs,
        concurrency=concurrency,
        corpus_role=corpus_role,
        bootstrap_samples=bootstrap_samples,
        seed=seed,
        protocol_path=REFERENCE_PROTOCOL_PATH,
        arms=REFERENCE_ARMS,
        comparison_pairs=REFERENCE_COMPARISONS,
        metrics=("executable", "reference"),
    )
