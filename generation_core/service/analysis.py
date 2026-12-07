from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel

from pipeline.model_analysis import equilibrium_analysis, model_facts
from pipeline.schemas import ModelDocument

router = APIRouter(prefix="/analysis", tags=["analysis"])


class AnalysisRequest(BaseModel):
    model: ModelDocument


class AnalysisResponse(BaseModel):
    kind: Literal["facts", "equilibria"]
    result: dict


@router.post("/facts", response_model=AnalysisResponse)
async def facts(request: AnalysisRequest) -> AnalysisResponse:
    result = await run_in_threadpool(model_facts, request.model)
    return AnalysisResponse(kind="facts", result=result)


@router.post("/equilibria", response_model=AnalysisResponse)
async def equilibria(request: AnalysisRequest) -> AnalysisResponse:
    try:
        result = await run_in_threadpool(equilibrium_analysis, request.model)
    except (ArithmeticError, TypeError, ValueError) as exc:
        raise HTTPException(422, "numerical analysis could not be completed") from exc
    return AnalysisResponse(kind="equilibria", result=result)
