import os
from pathlib import Path

from .generation import (
    _call_stage,
    _RepairBudget,
    _save_stage,
    conversation_history,
    generate_model,
    model_context,
)
from .llm import LLMClient
from .model_analysis import (
    equilibrium_analysis,
    equilibrium_markdown,
    model_facts,
    model_summary_markdown,
    wants_model_facts,
    wants_numerical_analysis,
)
from .prompts import CONVERSATION_PROMPT
from .schemas import (
    ConversationRequest,
    ConversationResponse,
    GenerationRequest,
    MessageDecision,
    ModelDocument,
)


def _analysis_documents(request: ConversationRequest) -> list[ModelDocument]:
    if request.base_model is None:
        return []
    documents = [*request.analysis_models, request.base_model]
    unique = {}
    for document in documents:
        unique[document.model_hash()] = document
    return list(unique.values())[-4:]


def _verified_context(request: ConversationRequest) -> tuple[str, dict | None, str | None]:
    if request.base_model is None:
        return "No canonical model is available.", None, None
    facts = model_facts(request.base_model)
    if wants_numerical_analysis(request.description):
        analyses = [
            (f"Документ {index}", document, equilibrium_analysis(document))
            for index, document in enumerate(_analysis_documents(request), 1)
        ]
        payload = {
            "kind": "equilibrium_analysis",
            "current_model_hash": request.base_model.model_hash(),
            "models": [
                {
                    "label": label,
                    "model_hash": document.model_hash(),
                    "analysis": analysis,
                }
                for label, document, analysis in analyses
            ],
        }
        return equilibrium_markdown(analyses), payload, "analysis"
    summary = model_summary_markdown(request.base_model)
    payload = {"kind": "model_facts", "facts": facts}
    return summary, payload, "facts" if wants_model_facts(request.description) else None


async def respond_to_message(
    request: ConversationRequest,
    llm: LLMClient,
    *,
    workdir: Path | None = None,
    max_repairs: int | None = None,
) -> ConversationResponse:
    from .routing import generate_with_routing

    return await generate_with_routing(
        llm, _respond_to_message_once, request, workdir=workdir, max_repairs=max_repairs
    )


async def _respond_to_message_once(
    request: ConversationRequest,
    llm: LLMClient,
    *,
    workdir: Path | None = None,
    max_repairs: int | None = None,
) -> ConversationResponse:
    repairs = (
        max_repairs if max_repairs is not None else int(os.environ.get("LLM_MAX_REPAIRS", "3"))
    )
    budget = _RepairBudget(max(0, min(repairs, 3)))
    _save_stage(workdir, "message")
    base_model = model_context(request.base_model) if request.base_model else "null"
    verified_context, analysis_payload, response_mode = _verified_context(request)
    decision = await _call_stage(
        llm,
        stage="message",
        prompt=CONVERSATION_PROMPT.format(
            history=conversation_history(request),
            base_model=base_model,
            verified_context=verified_context,
            description=request.description,
            mode=request.mode,
        ),
        system="You are a helpful system dynamics assistant. Return only JSON.",
        temperature=0.2,
        response_schema=MessageDecision.model_json_schema(),
        parser=MessageDecision.model_validate,
        budget=budget,
        workdir=workdir,
    )
    _save_stage(workdir, "message", decision.model_dump(mode="json"))

    if request.mode == "update" and request.base_model is None:
        raise ValueError("update mode requires a base model")
    if request.mode == "answer":
        decision = decision.model_copy(update={"action": "answer"})
    elif request.mode == "update":
        decision = decision.model_copy(update={"action": "update"})

    if decision.action in {"answer", "clarify"}:
        if decision.action == "answer" and response_mode is not None:
            _save_stage(workdir, "verified_analysis", analysis_payload)
            return ConversationResponse(kind="answer", assistant_text=verified_context)
        return ConversationResponse(
            kind="clarification" if decision.action == "clarify" else "answer",
            assistant_text=decision.assistant_text,
        )

    action = "generate" if request.base_model is None else decision.action
    document = await generate_model(
        GenerationRequest(
            description=request.description,
            history=request.history,
            base_model=request.base_model if action == "update" else None,
            assumption_policy=request.assumption_policy,
        ),
        llm,
        workdir=workdir,
        max_repairs=max_repairs,
    )
    document = document.model_copy(update={"assistant_text": decision.assistant_text})
    return ConversationResponse(
        kind="model",
        assistant_text=decision.assistant_text,
        model=document,
    )
