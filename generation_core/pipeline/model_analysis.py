from __future__ import annotations

import itertools
import math
import re
from typing import Any

import numpy as np
from scipy.optimize import root

from .codegen import expression_to_vensim
from .ir import constant_number, derivative_for, model_capabilities, walk
from .schemas import (
    BinaryExpression,
    Expression,
    ModelDocument,
    ReferenceExpression,
    TimeExpression,
)
from .simulation.scipy_runner import ScipyCompiler

_FACTS_PATTERN = re.compile(
    r"перечисл|полное содержимое|какие уравнения|начальн(?:ые|ых) услов|"
    r"list (?:the )?(?:equations|parameters)|model parameters|initial conditions",
    re.IGNORECASE,
)
_ANALYSIS_PATTERN = re.compile(
    r"равновес|собственн|устойчив|стабилиз|бифуркац|ляпунов|"
    r"equilib|eigen|stability|bifurcation|lyapunov",
    re.IGNORECASE,
)
_UNSUPPORTED_CAPABILITIES = {
    "subscripts",
    "lookup",
    "conditional",
    "events",
    "delay",
    "smooth",
}


def wants_model_facts(description: str) -> bool:
    return bool(_FACTS_PATTERN.search(description))


def wants_numerical_analysis(description: str) -> bool:
    return bool(_ANALYSIS_PATTERN.search(description))


def expression_text(document: ModelDocument, expression: Expression | None) -> str:
    if expression is None:
        return "0"
    names = {item.id: item.id for item in document.variables}
    tables = {item.id: item.id for item in document.tables}
    return expression_to_vensim(expression, names, tables)


def nonlinear_terms(document: ModelDocument) -> list[str]:
    stocks = {item.id for item in document.variables if item.kind == "stock"}
    found = set()
    for variable in document.variables:
        expression = getattr(variable, "expression", None)
        if expression is None:
            continue
        for node in walk(expression):
            nonlinear = False
            if isinstance(node, BinaryExpression):
                left, right = node.args
                left_stocks = {
                    item.name for item in walk(left) if isinstance(item, ReferenceExpression)
                } & stocks
                right_stocks = {
                    item.name for item in walk(right) if isinstance(item, ReferenceExpression)
                } & stocks
                if node.op == "mul":
                    nonlinear = bool(left_stocks and right_stocks)
                elif node.op == "div":
                    nonlinear = bool(right_stocks)
                elif node.op == "pow":
                    exponent = constant_number(right)
                    nonlinear = bool(left_stocks and exponent != 1)
            if nonlinear:
                found.add(expression_text(document, node))
    return sorted(found)


def model_facts(document: ModelDocument) -> dict[str, Any]:
    stocks = []
    equations = []
    parameters = []
    for variable in document.variables:
        if variable.kind == "stock":
            derivative = derivative_for(document, variable.id)
            stocks.append(
                {
                    "id": variable.id,
                    "initial": expression_text(document, variable.initial),
                    "derivative": expression_text(document, derivative),
                    "units": variable.units,
                }
            )
            equations.append(
                {
                    "id": f"d({variable.id})/dt",
                    "expression": expression_text(document, derivative),
                }
            )
        elif variable.kind == "constant":
            parameters.append(
                {
                    "id": variable.id,
                    "expression": expression_text(document, variable.expression),
                    "units": variable.units,
                }
            )
        else:
            equations.append(
                {
                    "id": variable.id,
                    "expression": expression_text(document, variable.expression),
                    "kind": variable.kind,
                }
            )
    return {
        "schema_version": "1.0",
        "source": "canonical_model_ast",
        "model_hash": document.model_hash(),
        "name": document.name,
        "time": document.time.model_dump(mode="json"),
        "stocks": stocks,
        "parameters": parameters,
        "equations": equations,
        "nonlinear_terms": nonlinear_terms(document),
        "validation": document.validation.status,
        "is_simulation": False,
    }


def model_summary_markdown(document: ModelDocument, *, max_variables: int = 50) -> str:
    facts = model_facts(document)
    lines = [
        "### Проверенная сводка модели",
        f"Источник: canonical AST, model hash `{facts['model_hash']}`.",
        "",
        f"**Время:** от {document.time.initial_time:g} до {document.time.final_time:g} "
        f"{document.time.unit}; шаг {document.time.time_step:g}, saveper {document.time.saveper:g}.",
        "",
        "**Начальные условия:**",
    ]
    lines.extend(f"- `{item['id']}(0) = {item['initial']}`" for item in facts["stocks"])
    lines.extend(["", "**Параметры:**"])
    lines.extend(f"- `{item['id']} = {item['expression']}`" for item in facts["parameters"])
    lines.extend(["", "**Уравнения и выражения:**"])
    equations = facts["equations"]
    for item in equations[:max_variables]:
        lines.append(f"- `{item['id']} = {item['expression']}`")
    if len(equations) > max_variables:
        lines.append(f"- … ещё {len(equations) - max_variables} выражений")
    lines.extend(["", "**Нелинейные члены:**"])
    if facts["nonlinear_terms"]:
        lines.extend(f"- `{item}`" for item in facts["nonlinear_terms"])
    else:
        lines.append("- Отдельные нелинейные члены запасов не выявлены этим структурным анализом.")
    lines.extend(
        [
            "",
            "Это детерминированная сводка структуры, а не результат симуляции или доказательство "
            "качественного поведения траекторий.",
        ]
    )
    return "\n".join(lines)


def _contains_time(document: ModelDocument) -> bool:
    for variable in document.variables:
        for attribute in ("expression", "initial", "derivative"):
            expression = getattr(variable, attribute, None)
            if expression is not None and any(
                isinstance(node, TimeExpression) for node in walk(expression)
            ):
                return True
    return False


def _classify(eigenvalues: np.ndarray, tolerance: float) -> str:
    real = eigenvalues.real
    positive = np.any(real > tolerance)
    negative = np.any(real < -tolerance)
    marginal = np.any(np.abs(real) <= tolerance)
    if positive and negative:
        return "saddle"
    if positive:
        return "unstable_focus" if np.any(np.abs(eigenvalues.imag) > tolerance) else "unstable"
    if negative and not marginal:
        return "stable_focus" if np.any(np.abs(eigenvalues.imag) > tolerance) else "stable_node"
    return "nonhyperbolic_or_marginal"


def _jacobian(derivatives, state: np.ndarray) -> np.ndarray:
    result = np.empty((len(state), len(state)), dtype=float)
    for index in range(len(state)):
        step = 1e-6 * (1 + abs(state[index]))
        upper = state.copy()
        lower = state.copy()
        upper[index] += step
        lower[index] -= step
        result[:, index] = (derivatives(upper) - derivatives(lower)) / (2 * step)
    return result


def equilibrium_analysis(document: ModelDocument) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema_version": "1.0",
        "source": "numerical_analysis",
        "model_hash": document.model_hash(),
        "method": "scipy.optimize.root; central finite-difference Jacobian; numpy.linalg.eigvals",
        "completeness": "candidate_equilibria_only_not_exhaustive",
        "equilibria": [],
        "limitations": [
            "Local root finding does not prove that all equilibria were found.",
            "Linear eigenvalue classification does not prove global stability or chaos.",
            "This analysis is not a trajectory simulation or a Lyapunov exponent calculation.",
        ],
    }
    unsupported = set(model_capabilities(document)) & _UNSUPPORTED_CAPABILITIES
    if unsupported:
        return {
            **result,
            "status": "unsupported",
            "reason": f"unsupported capabilities: {', '.join(sorted(unsupported))}",
        }
    if _contains_time(document):
        return {
            **result,
            "status": "non_autonomous",
            "reason": "time-dependent equations do not have autonomous equilibria in this analysis",
        }
    stocks = [item for item in document.variables if item.kind == "stock"]
    if not stocks or len(stocks) > 6:
        return {
            **result,
            "status": "unsupported",
            "reason": "equilibrium analysis requires between 1 and 6 stocks",
        }
    namespace = ScipyCompiler(document, {}).compile()
    size = len(stocks)
    initial = np.asarray(
        namespace["_initial"](document.time.initial_time, np.zeros(len(document.variables))),
        dtype=float,
    )

    def derivatives(state: np.ndarray) -> np.ndarray:
        values = np.asarray(namespace["_derivatives"](0.0, state), dtype=float)
        if not np.all(np.isfinite(values)):
            raise ValueError("non-finite derivative")
        return values

    scale = max(
        [1.0, float(np.max(np.abs(initial), initial=0.0))]
        + [
            math.sqrt(abs(value))
            for item in document.variables
            if item.kind == "constant"
            for value in [constant_number(item.expression)]
            if value is not None
        ]
    )
    seeds = [initial, np.zeros(size), -initial]
    factors = (0.5, 1.0, 2.0, 4.0) if size <= 4 else (1.0, 2.0)
    seeds.extend(
        factor * scale * np.asarray(signs, dtype=float)
        for factor in factors
        for signs in itertools.product((-1.0, 1.0), repeat=size)
    )
    candidates: list[np.ndarray] = []
    residual_tolerance = 1e-7
    for seed in seeds:
        try:
            solution = root(derivatives, seed, method="hybr", options={"maxfev": 500})
            point = np.asarray(solution.x, dtype=float)
            residual = float(np.max(np.abs(derivatives(point))))
        except (ArithmeticError, TypeError, ValueError):
            continue
        if (
            not np.all(np.isfinite(point))
            or np.max(np.abs(point)) > 1e8
            or residual > residual_tolerance
        ):
            continue
        if not any(np.allclose(point, item, rtol=0, atol=1e-6) for item in candidates):
            candidates.append(point)
    candidates.sort(key=lambda point: tuple(np.round(point, 10)))
    equilibria = []
    for point in candidates:
        values = derivatives(point)
        jacobian = _jacobian(derivatives, point)
        eigenvalues = np.linalg.eigvals(jacobian)
        eigenvalues = sorted(eigenvalues, key=lambda value: (value.real, value.imag))
        equilibria.append(
            {
                "point": {item.id: float(point[index]) for index, item in enumerate(stocks)},
                "residual_max_abs": float(np.max(np.abs(values))),
                "jacobian_method": "central_finite_difference",
                "eigenvalues": [
                    {"real": float(value.real), "imag": float(value.imag)} for value in eigenvalues
                ],
                "classification": _classify(np.asarray(eigenvalues), 1e-6),
            }
        )
    return {
        **result,
        "status": "ok" if equilibria else "no_equilibria_found",
        "seed_count": len(seeds),
        "residual_tolerance": residual_tolerance,
        "equilibria": equilibria,
    }


def _number(value: float) -> str:
    return f"{value:.8g}"


def equilibrium_markdown(analyses: list[tuple[str, ModelDocument, dict[str, Any]]]) -> str:
    lines = [
        "### Проверенный численный анализ равновесий",
        "Числа ниже вычислены из canonical AST, а не предложены языковой моделью.",
    ]
    for label, document, analysis in analyses:
        facts = model_facts(document)
        parameters = ", ".join(
            f"{item['id']}={item['expression']}" for item in facts["parameters"]
        )
        lines.extend(
            [
                "",
                f"#### {label}: {document.name}",
                f"Model hash `{document.model_hash()}`. Параметры: {parameters}.",
            ]
        )
        if analysis["status"] != "ok":
            lines.append(f"Расчёт не выполнен: `{analysis['status']}` — {analysis.get('reason', '')}")
            continue
        for equilibrium in analysis["equilibria"]:
            point = ", ".join(
                f"{name}={_number(value)}" for name, value in equilibrium["point"].items()
            )
            eigenvalues = ", ".join(
                _number(value["real"])
                + (f"{value['imag']:+.3g}i" if abs(value["imag"]) > 1e-8 else "")
                for value in equilibrium["eigenvalues"]
            )
            lines.extend(
                [
                    f"- Равновесие: `{point}`.",
                    f"  Собственные значения Jacobian: `{eigenvalues}`.",
                    f"  Линейная классификация: **{equilibrium['classification']}**; "
                    f"остаток {equilibrium['residual_max_abs']:.2e}.",
                ]
            )
    lines.extend(
        [
            "",
            "Ограничения: найдены кандидаты локальным численным методом, перечень не доказан "
            "как полный. Линейная классификация не доказывает глобальную устойчивость или хаос. "
            "Симуляция траекторий и вычисление показателей Ляпунова здесь не выполнялись.",
        ]
    )
    return "\n".join(lines)
