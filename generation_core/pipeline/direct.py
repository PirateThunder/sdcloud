from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .description_scope import validate_description_scope
from .exceptions import LLMResponseError, ModelValidationError
from .generation import (
    _VARIABLES_RESPONSE_SCHEMA,
    _call_stage,
    _complete_document,
    _description,
    _merge,
    _repair,
    _repair_context,
    _RepairBudget,
    _save_stage,
    _smoke,
    _validated,
    _variable_response,
)
from .llm import LLMClient
from .prompts import DIRECT_GENERATION_PROMPT, REPAIR_PROMPT
from .schemas import GenerationRequest, ModelDocument, ValidationIssue


async def generate_direct_model(
    request: GenerationRequest,
    llm: LLMClient,
    *,
    workdir: Path | None = None,
    max_repairs: int = 0,
) -> ModelDocument:
    validate_description_scope(request.description)
    description = _description(request)
    budget = _RepairBudget(max(0, min(max_repairs, 3)))

    def parse_response(response: Any) -> tuple[dict, list]:
        metadata, raw = _variable_response(
            response,
            default_time=request.base_model.time if request.base_model else None,
        )
        expressions = {
            item["id"]: item["expression"]
            for item in raw
            if item.get("kind") != "stock" and item.get("expression") is not None
        }
        variables = _merge(
            raw,
            expressions,
            time_unit=(metadata.get("time") or {}).get("unit", "year"),
        )
        return metadata, variables

    metadata, variables = await _call_stage(
        llm,
        stage="direct",
        prompt=DIRECT_GENERATION_PROMPT.format(description=description),
        system="You create complete system dynamics models in one response. Return only JSON.",
        temperature=0.2,
        response_schema=_VARIABLES_RESPONSE_SCHEMA,
        parser=parse_response,
        budget=budget,
        workdir=workdir,
    )
    if request.assumption_policy == "require_explicit" and any(
        item.get("requires_confirmation") for item in metadata.get("assumptions", [])
    ):
        raise ModelValidationError("MISSING_PARAMETER: explicit parameter values are required")
    base = request.base_model
    document = ModelDocument(
        id=base.id if base else "model",
        name=metadata.get("name") or (base.name if base else "System dynamics model"),
        description=base.description if base else request.description,
        time=metadata["time"],
        variables=variables,
        tables=metadata.get("tables", []),
        assumptions=metadata.get("assumptions", []),
        provenance=base.provenance if base else {"kind": "text_generation"},
    )
    _save_stage(workdir, "validation")
    document, errors = _validated(document)
    last_repair_error: Exception | None = None
    while True:
        if not errors:
            _save_stage(workdir, "smoke")
            try:
                smoke = _smoke(document)
            except ModelValidationError as exc:
                errors = [
                    ValidationIssue(
                        code="SMOKE_SIMULATION",
                        severity="error",
                        path="simulation",
                        message=str(exc)[:2000],
                    )
                ]
                _save_stage(workdir, "smoke", {"error": str(exc)})
            else:
                _save_stage(workdir, "smoke", smoke)
        if not errors:
            break
        if not budget.take():
            break
        attempt = budget.attempts
        prompt_errors = list(errors)
        if last_repair_error is not None:
            prompt_errors.append(
                ValidationIssue(
                    code="INVALID_REPAIR_RESPONSE",
                    severity="error",
                    path=f"direct_repair_{attempt - 1}",
                    message=str(last_repair_error)[:2000],
                )
            )
        _save_stage(
            workdir,
            f"direct_repair_{attempt}",
            [item.model_dump(mode="json") for item in prompt_errors],
        )
        try:
            response = await llm.chat_json(
                REPAIR_PROMPT.format(
                    brief="Direct one-shot generation; no separate ModelBrief is available.",
                    pattern="The pattern library is disabled for this direct arm.",
                    errors=json.dumps(
                        [item.model_dump(mode="json") for item in prompt_errors],
                        ensure_ascii=False,
                        indent=2,
                    ),
                    document=json.dumps(_repair_context(document), ensure_ascii=False, indent=2),
                ),
                stage=f"direct_repair_{attempt}",
                system="You repair system dynamics models using validator errors. Return only JSON.",
                temperature=0.1,
                response_schema=_VARIABLES_RESPONSE_SCHEMA,
            )
            _save_stage(workdir, f"direct_repair_{attempt}_response", response)
            candidate = _repair(
                document,
                response,
                attempt,
                preserve_topology=not any(
                    token in issue.code
                    for issue in prompt_errors
                    for token in ("TOPOLOGY", "FLOW", "DERIVATIVE", "SEMANTIC")
                ),
                preserve_kinds=not any(
                    token in issue.code
                    for issue in prompt_errors
                    for token in ("TOPOLOGY", "FLOW", "DERIVATIVE", "SEMANTIC")
                ),
            )
            document, errors = _validated(candidate)
        except (LLMResponseError, ModelValidationError, ValidationError) as exc:
            last_repair_error = exc
            _save_stage(workdir, f"direct_repair_{attempt}_error", {"error": str(exc)})
            continue
        last_repair_error = None
    if errors:
        detail = "; ".join(
            f"{item.code} at {item.path}: {item.message}" for item in errors[:10]
        )
        if last_repair_error is not None:
            detail = f"{detail}; last repair response failed: {last_repair_error}"
        raise ModelValidationError(detail, repair_attempts=budget.attempts)
    document = document.model_copy(update={"repair_attempts": budget.attempts})
    _save_stage(workdir, "validation", document.validation.model_dump(mode="json"))
    return _complete_document(document, workdir=workdir)
