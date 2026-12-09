"""JSON-Schema based configuration validation (reusable by future UI/API).

We deliberately use the established ``jsonschema`` library rather than a custom
validation engine.
"""
from __future__ import annotations

from typing import Any, Mapping

from jsonschema import Draft7Validator, FormatChecker

from .errors import PluginConfigError


def _format_error(error) -> str:
    path = ".".join(str(p) for p in error.path)
    return f"{path}: {error.message}" if path else error.message


def validate_config(schema: Mapping[str, Any], config: Any) -> list[str]:
    """Return a list of human-readable validation errors (empty when valid)."""
    validator = Draft7Validator(schema, format_checker=FormatChecker())
    errors = sorted(
        validator.iter_errors(config), key=lambda e: list(map(str, e.path))
    )
    return [_format_error(error) for error in errors]


def assert_valid_config(schema: Mapping[str, Any], config: Any) -> None:
    errors = validate_config(schema, config)
    if errors:
        raise PluginConfigError(errors)
