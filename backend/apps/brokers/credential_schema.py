"""JSON-Schema validation for broker credential *structure* (never values logged)."""
from __future__ import annotations

from typing import Any, Mapping

from jsonschema import Draft7Validator, FormatChecker


def _format_error(error) -> str:
    """Produce a safe message that never echoes the submitted value.

    jsonschema messages can include the invalid instance (which for credentials
    may be a secret), so we emit only the field path and a constraint hint.
    """
    path = ".".join(str(p) for p in error.path) or "(root)"
    validator = error.validator
    if validator == "required":
        missing = error.validator_value
        return f"{path}: missing required field(s): {', '.join(missing)}"
    if validator == "additionalProperties":
        return f"{path}: contains unexpected field(s); only allowed fields are permitted."
    return f"{path}: invalid value for '{validator}' constraint."


def validate_credential_schema(schema: Mapping[str, Any], data: Any) -> list[str]:
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(data), key=lambda e: list(map(str, e.path)))
    return [_format_error(e) for e in errors]


def credential_fields(schema: Mapping[str, Any]) -> list[dict]:
    """Describe fields (names/metadata only, never values) for UI + masking."""
    props = schema.get("properties", {}) if isinstance(schema, Mapping) else {}
    required = set(schema.get("required", [])) if isinstance(schema, Mapping) else set()
    fields: list[dict] = []
    for name, spec in props.items():
        if not isinstance(spec, Mapping):
            continue
        fields.append(
            {
                "name": name,
                "required": name in required,
                "secret": bool(spec.get("x-secret")),
                "hint": bool(spec.get("x-hint")),
                "type": spec.get("type", "string"),
                "description": spec.get("description", ""),
            }
        )
    return fields
