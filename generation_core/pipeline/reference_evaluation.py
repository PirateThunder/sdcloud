from __future__ import annotations

import math
from typing import Any

import numpy as np

from .expression_parser import parse_expression
from .ir import constant_number, derivative_for
from .ode_equivalence import _equivalent
from .schemas import (
    ConstantVariable,
    ModelDocument,
    SimulationParameters,
    SimulationResult,
    StockVariable,
    TimeSettings,
)
from .simulation import simulate_model
from .units import canonical_time_unit
from .validation import finalize_model


def reference_document(specification: dict[str, Any]) -> ModelDocument:
    variables = [
        StockVariable(
            id=stock["id"],
            kind="stock",
            initial=parse_expression(str(stock["initial"])),
            derivative=parse_expression(stock["derivative"]),
            units=stock["units"],
        )
        for stock in specification["stocks"]
    ]
    variables.extend(
        ConstantVariable(
            id=constant["id"],
            kind="constant",
            expression=parse_expression(str(constant["value"])),
            units=constant["units"],
        )
        for constant in specification.get("constants", [])
    )
    return finalize_model(
        ModelDocument(
            name=specification.get("name", "Reference model"),
            description=specification.get("description", "Source-backed reference model"),
            time=TimeSettings.model_validate(specification["time"]),
            variables=variables,
            provenance={"kind": "reference"},
        )
    )


def _literal_or_constant(expression, constants: dict[str, float]) -> float | None:
    value = constant_number(expression)
    if value is not None:
        return value
    name = getattr(expression, "name", None)
    return constants.get(name)


def reference_structure_metrics(
    document: ModelDocument, specification: dict[str, Any]
) -> dict[str, Any]:
    generated = {variable.id: variable for variable in document.variables}
    expected_stocks = {stock["id"]: stock for stock in specification["stocks"]}
    expected_constants = {
        constant["id"]: constant for constant in specification.get("constants", [])
    }
    generated_stocks = {
        variable.id for variable in document.variables if variable.kind == "stock"
    }
    generated_constants = {
        variable.id: variable
        for variable in document.variables
        if variable.kind == "constant"
    }
    stock_set_pass = generated_stocks == set(expected_stocks)
    constant_set_pass = set(generated_constants) == set(expected_constants)
    constant_values = {}
    constants_pass = True
    for identifier, expected in expected_constants.items():
        variable = generated_constants.get(identifier)
        value = constant_number(variable.expression) if variable is not None else None
        expected_value = float(expected["value"])
        constants_pass = constants_pass and value is not None and math.isclose(
            value, expected_value, rel_tol=0.0, abs_tol=0.0
        )
        if value is not None:
            constant_values[identifier] = value
    initial_pass = True
    units_pass = True
    derivative_pass = True
    derivative_details = {}
    for identifier, expected in expected_stocks.items():
        variable = generated.get(identifier)
        if variable is None or variable.kind != "stock":
            initial_pass = False
            units_pass = False
            derivative_pass = False
            derivative_details[identifier] = "missing"
            continue
        expected_initial = _literal_or_constant(
            parse_expression(str(expected["initial"])), constant_values
        )
        actual_initial = _literal_or_constant(variable.initial, constant_values)
        initial_pass = initial_pass and (
            expected_initial is not None
            and actual_initial is not None
            and math.isclose(actual_initial, expected_initial, rel_tol=0.0, abs_tol=0.0)
        )
        units_pass = units_pass and variable.units == expected["units"]
        actual_derivative = derivative_for(document, identifier)
        if actual_derivative is None:
            equivalent = False
        else:
            equivalent = _equivalent(
                parse_expression(expected["derivative"]),
                actual_derivative,
                document.variables,
            )
        derivative_details[identifier] = equivalent
        derivative_pass = derivative_pass and equivalent is True
    reference_time = specification["time"]
    time_pass = (
        canonical_time_unit(document.time.unit)
        == canonical_time_unit(reference_time["unit"])
        and math.isclose(
            document.time.initial_time,
            float(reference_time.get("initial_time", 0.0)),
            rel_tol=0.0,
            abs_tol=1e-12,
        )
        and math.isclose(
            document.time.final_time,
            float(reference_time["final_time"]),
            rel_tol=0.0,
            abs_tol=1e-12,
        )
    )
    structure_pass = all(
        (
            stock_set_pass,
            constant_set_pass,
            constants_pass,
            initial_pass,
            units_pass,
            derivative_pass,
            time_pass,
        )
    )
    return {
        "reference_stock_set_pass": stock_set_pass,
        "reference_constant_set_pass": constant_set_pass,
        "reference_constants_pass": constants_pass,
        "reference_initial_pass": initial_pass,
        "reference_units_pass": units_pass,
        "reference_derivative_pass": derivative_pass,
        "reference_time_pass": time_pass,
        "reference_structure_pass": structure_pass,
        "reference_derivative_details": derivative_details,
    }


def reference_trajectory_metrics(
    result: SimulationResult,
    specification: dict[str, Any],
) -> dict[str, Any]:
    reference = reference_document(specification)
    reference_time = reference.time
    reference_result = simulate_model(
        reference,
        SimulationParameters(
            engine="scipy",
            integration_method="dop853",
            time_step=reference_time.time_step,
            saveper=reference_time.saveper,
            rtol=1e-10,
            atol=1e-12,
        ),
    )
    tolerance = specification.get("tolerance", {})
    rtol = float(tolerance.get("rtol", 1e-3))
    atol = float(tolerance.get("atol", 1e-5))
    compared_points = 0
    failed_points = 0
    max_absolute_error = 0.0
    max_relative_error = 0.0
    coverage = bool(result.time) and (
        result.time[0] <= reference_result.time[0]
        and result.time[-1] >= reference_result.time[-1]
    )
    for stock in specification["stocks"]:
        identifier = stock["id"]
        actual = result.variables.get(identifier)
        if actual is None:
            failed_points += len(reference_result.time)
            continue
        interpolated = np.interp(
            reference_result.time,
            result.time,
            actual,
        )
        for expected, observed in zip(
            reference_result.variables[identifier], interpolated, strict=True
        ):
            error = abs(float(observed) - expected)
            compared_points += 1
            failed_points += not math.isclose(
                float(observed), expected, rel_tol=rtol, abs_tol=atol
            )
            max_absolute_error = max(max_absolute_error, error)
            max_relative_error = max(
                max_relative_error, error / max(abs(expected), atol)
            )
    passed = coverage and compared_points > 0 and failed_points == 0
    return {
        "reference_trajectory_pass": passed,
        "reference_trajectory": {
            "coverage": coverage,
            "compared_points": compared_points,
            "failed_points": failed_points,
            "max_absolute_error": max_absolute_error,
            "max_relative_error": max_relative_error,
            "rtol": rtol,
            "atol": atol,
            "reference_method": "dop853",
            "reference_rtol": 1e-10,
            "reference_atol": 1e-12,
        },
    }


def evaluate_reference_case(
    document: ModelDocument,
    specification: dict[str, Any],
    result: SimulationResult,
) -> dict[str, Any]:
    structure = reference_structure_metrics(document, specification)
    trajectory = reference_trajectory_metrics(result, specification)
    return {
        **structure,
        **trajectory,
        "reference_pass": (
            structure["reference_structure_pass"]
            and trajectory["reference_trajectory_pass"]
        ),
    }
