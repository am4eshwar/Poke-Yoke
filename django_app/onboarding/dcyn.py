""" DCYN — Deterministic Check Yes/No Library """


from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# Data Classes — Immutable Result Types

@dataclass(frozen=True)
class DCYNCheck:
    """ Result of a single binary Yes/No check. """

    name: str
    field_name: str
    passed: bool
    reason: str

    @property
    def verdict(self) -> str:
        """ Return 'YES' or 'NO' — the binary DCYN output. """
        return "YES" if self.passed else "NO"


@dataclass(frozen=True)
class DCYNResult:
    """ Aggregated result of all checks for a single field. """

    field_name: str
    passed: bool
    checks: tuple[DCYNCheck, ...] = field(default_factory=tuple)

    @property
    def failed_checks(self) -> list[DCYNCheck]:
        """ Return only the checks that failed (verdict = NO). """
        return [c for c in self.checks if not c.passed]

    @property
    def error_messages(self) -> list[str]:
        """ Return human-readable error messages from failed checks. """
        return [c.reason for c in self.failed_checks]

    def to_dict(self) -> dict:
        """ Serialize to a dictionary for API responses. """
        return {
            "field": self.field_name,
            "passed": self.passed,
            "verdict": "YES" if self.passed else "NO",
            "checks": [
                {
                    "name": c.name,
                    "verdict": c.verdict,
                    "reason": c.reason,
                }
                for c in self.checks
            ],
        }


# Field Specification — Declarative Validation Rules

@dataclass(frozen=True)
class DCYNFieldSpec:
    """ Specification for a single field's validation rules. """

    name: str
    required: bool = True
    field_type: type | tuple[type, ...] = str
    pattern: str | None = None
    min_length: int | None = None
    max_length: int | None = None
    min_value: float | None = None
    max_value: float | None = None
    choices: tuple[str, ...] | None = None
    custom_check: Callable[[Any], bool] | None = None
    custom_check_name: str = "CUSTOM"


# Student Onboarding Field Specifications

STUDENT_ONBOARDING_SPECS: tuple[DCYNFieldSpec, ...] = (
    # 1. student_id: STRING, REQUIRED, format STU-XXXXX
    DCYNFieldSpec(
        name="student_id",
        required=True,
        field_type=str,
        pattern=r"^STU-\d{5}$",
        min_length=9,
        max_length=9,
    ),
    # 2. full_name: STRING, REQUIRED
    DCYNFieldSpec(
        name="full_name",
        required=True,
        field_type=str,
        min_length=2,
        max_length=200,
    ),
    # 3. email: STRING, REQUIRED, email format
    DCYNFieldSpec(
        name="email",
        required=True,
        field_type=str,
        pattern=r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$",
        max_length=254,
    ),
    # 4. department: STRING, REQUIRED, enumerated
    DCYNFieldSpec(
        name="department",
        required=True,
        field_type=str,
        choices=("CS", "EE", "ME", "CE", "BIO", "CHEM", "PHYS", "MATH", "BUS", "LAW"),
    ),
    # 5. enrollment_date: DATE, REQUIRED, ISO 8601
    DCYNFieldSpec(
        name="enrollment_date",
        required=True,
        field_type=str,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
    ),
    # 6. gpa: FLOAT64, NULLABLE, range 0.00–4.00
    DCYNFieldSpec(
        name="gpa",
        required=False,
        field_type=(int, float),
        min_value=0.0,
        max_value=4.0,
    ),
    # 7. phone: STRING, NULLABLE, E.164 format
    DCYNFieldSpec(
        name="phone",
        required=False,
        field_type=str,
        pattern=r"^\+[1-9]\d{6,14}$",
    ),
    # 8. address: STRING, NULLABLE
    DCYNFieldSpec(
        name="address",
        required=False,
        field_type=str,
        max_length=500,
    ),
    # 9. consent_data_processing: BOOLEAN, REQUIRED, must be True
    DCYNFieldSpec(
        name="consent_data_processing",
        required=True,
        field_type=bool,
        custom_check=lambda v: v is True,
        custom_check_name="CONSENT_REQUIRED",
    ),
    # 10. consent_communications: BOOLEAN, REQUIRED
    DCYNFieldSpec(
        name="consent_communications",
        required=True,
        field_type=bool,
    ),
    # 11. region: STRING, REQUIRED, enumerated (matches RLS policy)
    DCYNFieldSpec(
        name="region",
        required=True,
        field_type=str,
        choices=("APAC", "EMEA", "AMER"),
    ),
    # 12. status: STRING, REQUIRED, enumerated
    DCYNFieldSpec(
        name="status",
        required=True,
        field_type=str,
        choices=("ACTIVE", "INACTIVE", "GRADUATED", "SUSPENDED"),
    ),
    # 13. ingested_at: TIMESTAMP, auto-generated — NOT validated here
)


# DCYN Validator — The Core Engine

class DCYNValidator:
    """ Deterministic Check Yes/No Validator. """

    def __init__(self, specs: tuple[DCYNFieldSpec, ...] | list[DCYNFieldSpec]):
        self._specs = {spec.name: spec for spec in specs}

    @property
    def field_names(self) -> list[str]:
        """ Return all registered field names. """
        return list(self._specs.keys())

    def validate_field(self, spec: DCYNFieldSpec, value: Any) -> DCYNResult:
        """ Run the DCYN check chain on a single field value. """
        checks: list[DCYNCheck] = []

        # Check 1: PRESENT
        is_present = value is not None and value != ""
        if spec.required:
            checks.append(DCYNCheck(
                name="PRESENT",
                field_name=spec.name,
                passed=is_present,
                reason=(
                    "PRESENT: Value is provided"
                    if is_present
                    else f"PRESENT: Required field '{spec.name}' is missing or empty"
                ),
            ))
            if not is_present:
                # Short-circuit: required field is absent
                return DCYNResult(
                    field_name=spec.name,
                    passed=False,
                    checks=tuple(checks),
                )
        else:
            checks.append(DCYNCheck(
                name="PRESENT",
                field_name=spec.name,
                passed=True,
                reason=(
                    "PRESENT: Value is provided"
                    if is_present
                    else f"PRESENT: Optional field '{spec.name}' is absent (acceptable)"
                ),
            ))
            if not is_present:
                # Optional field is absent — all remaining checks pass trivially
                return DCYNResult(
                    field_name=spec.name,
                    passed=True,
                    checks=tuple(checks),
                )

        # Check 2: TYPE
        type_ok = isinstance(value, spec.field_type)
        # Special case: Python's bool is a subclass of int, so
        if spec.field_type in (int, float, (int, float)) and isinstance(value, bool):
            type_ok = False
        checks.append(DCYNCheck(
            name="TYPE",
            field_name=spec.name,
            passed=type_ok,
            reason=(
                f"TYPE: Value is {type(value).__name__} (expected {_type_name(spec.field_type)})"
                if type_ok
                else f"TYPE: Expected {_type_name(spec.field_type)}, got {type(value).__name__}"
            ),
        ))
        if not type_ok:
            return DCYNResult(
                field_name=spec.name,
                passed=False,
                checks=tuple(checks),
            )

        # Check 3: FORMAT (regex pattern)
        if spec.pattern is not None and isinstance(value, str):
            format_ok = bool(re.match(spec.pattern, value))
            checks.append(DCYNCheck(
                name="FORMAT",
                field_name=spec.name,
                passed=format_ok,
                reason=(
                    f"FORMAT: Value matches pattern {spec.pattern}"
                    if format_ok
                    else f"FORMAT: Value does not match pattern {spec.pattern}"
                ),
            ))
            if not format_ok:
                return DCYNResult(
                    field_name=spec.name,
                    passed=False,
                    checks=tuple(checks),
                )

        # Check 4: RANGE (length or value bounds)
        range_checks = _check_range(spec, value)
        checks.extend(range_checks)
        if any(not c.passed for c in range_checks):
            return DCYNResult(
                field_name=spec.name,
                passed=False,
                checks=tuple(checks),
            )

        # Check 5: ALLOWED (enumerated choices)
        if spec.choices is not None:
            allowed_ok = value in spec.choices
            checks.append(DCYNCheck(
                name="ALLOWED",
                field_name=spec.name,
                passed=allowed_ok,
                reason=(
                    f"ALLOWED: Value '{value}' is in allowed set"
                    if allowed_ok
                    else f"ALLOWED: Value '{value}' not in {list(spec.choices)}"
                ),
            ))
            if not allowed_ok:
                return DCYNResult(
                    field_name=spec.name,
                    passed=False,
                    checks=tuple(checks),
                )

        # Check 6: CUSTOM (predicate function)
        if spec.custom_check is not None:
            custom_ok = spec.custom_check(value)
            checks.append(DCYNCheck(
                name=spec.custom_check_name,
                field_name=spec.name,
                passed=custom_ok,
                reason=(
                    f"{spec.custom_check_name}: Custom check passed"
                    if custom_ok
                    else f"{spec.custom_check_name}: Custom check failed for '{spec.name}'"
                ),
            ))
            if not custom_ok:
                return DCYNResult(
                    field_name=spec.name,
                    passed=False,
                    checks=tuple(checks),
                )

        # All checks passed
        return DCYNResult(
            field_name=spec.name,
            passed=True,
            checks=tuple(checks),
        )

    def validate_payload(self, payload: dict[str, Any]) -> dict[str, DCYNResult]:
        """ Validate an entire payload against all field specifications. """
        results: dict[str, DCYNResult] = {}
        for name, spec in self._specs.items():
            value = payload.get(name)
            results[name] = self.validate_field(spec, value)
        return results

    def is_valid(self, payload: dict[str, Any]) -> bool:
        """ Return True only if ALL fields pass ALL checks. """
        results = self.validate_payload(payload)
        return all(r.passed for r in results.values())

    def get_errors(self, payload: dict[str, Any]) -> dict[str, list[str]]:
        """ Return a dict of field name → error messages for failed fields. """
        results = self.validate_payload(payload)
        errors: dict[str, list[str]] = {}
        for name, result in results.items():
            if not result.passed:
                errors[name] = result.error_messages
        return errors

    def get_full_report(self, payload: dict[str, Any]) -> dict:
        """ Return a complete DCYN validation report. """
        results = self.validate_payload(payload)
        return {
            "valid": all(r.passed for r in results.values()),
            "total_fields": len(results),
            "passed_fields": sum(1 for r in results.values() if r.passed),
            "failed_fields": sum(1 for r in results.values() if not r.passed),
            "fields": {name: r.to_dict() for name, r in results.items()},
        }


# Pre-configured Validator Instance

student_onboarding_validator = DCYNValidator(STUDENT_ONBOARDING_SPECS)


# Private Helper Functions

def _type_name(t: type | tuple) -> str:
    """ Format a type or tuple of types as a readable string. """
    if isinstance(t, tuple):
        return " | ".join(cls.__name__ for cls in t)
    return t.__name__


def _check_range(spec: DCYNFieldSpec, value: Any) -> list[DCYNCheck]:
    """ Generate RANGE checks for string length and numeric bounds. """
    checks: list[DCYNCheck] = []

    # String length checks
    if isinstance(value, str):
        if spec.min_length is not None:
            ok = len(value) >= spec.min_length
            checks.append(DCYNCheck(
                name="RANGE",
                field_name=spec.name,
                passed=ok,
                reason=(
                    f"RANGE: Length {len(value)} >= minimum {spec.min_length}"
                    if ok
                    else f"RANGE: Length {len(value)} < minimum {spec.min_length}"
                ),
            ))
        if spec.max_length is not None:
            ok = len(value) <= spec.max_length
            checks.append(DCYNCheck(
                name="RANGE",
                field_name=spec.name,
                passed=ok,
                reason=(
                    f"RANGE: Length {len(value)} <= maximum {spec.max_length}"
                    if ok
                    else f"RANGE: Length {len(value)} > maximum {spec.max_length}"
                ),
            ))

    # Numeric value checks
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if spec.min_value is not None:
            ok = value >= spec.min_value
            checks.append(DCYNCheck(
                name="RANGE",
                field_name=spec.name,
                passed=ok,
                reason=(
                    f"RANGE: Value {value} >= minimum {spec.min_value}"
                    if ok
                    else f"RANGE: Value {value} < minimum {spec.min_value}"
                ),
            ))
        if spec.max_value is not None:
            ok = value <= spec.max_value
            checks.append(DCYNCheck(
                name="RANGE",
                field_name=spec.name,
                passed=ok,
                reason=(
                    f"RANGE: Value {value} <= maximum {spec.max_value}"
                    if ok
                    else f"RANGE: Value {value} > maximum {spec.max_value}"
                ),
            ))

    return checks
