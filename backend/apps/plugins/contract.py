"""The strategy plugin contract.

Every strategy must implement ``StrategyPlugin`` and expose ``PluginMetadata``.
The contract is intentionally free of Django/ORM/HTTP/broker concerns.
"""
from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Mapping

from .config import validate_config as _validate_schema
from .context import StrategyContext
from .errors import PluginConfigError, PluginMetadataError
from .runtime import StrategyRuntime
from .versioning import (
    PLUGIN_CONTRACT_VERSION,
    is_contract_compatible,
    parse_semver,
)

_PLUGIN_ID_RE = re.compile(r"^[a-z][a-z0-9_.-]{2,63}$")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,99}$")

KNOWN_CAPABILITIES = {
    "initialize",
    "configure",
    "start",
    "stop",
    "reset",
    "health",
    "cleanup",
}
KNOWN_INTERFACES = {
    "config",
    "logger",
    "clock",
    "entitlements",
    "market_data",
    "broker",
    "risk",
    "execution",
    "notifications",
    "state",
}

HEALTH_OK = "OK"
HEALTH_DEGRADED = "DEGRADED"
HEALTH_FAIL = "FAIL"


@dataclass(frozen=True)
class PluginMetadata:
    plugin_id: str
    name: str
    description: str
    plugin_version: str
    strategy_version: str
    provider: str
    strategy_slug: str
    contract_version: str
    config_schema: Mapping[str, Any]
    default_config: Mapping[str, Any] = field(default_factory=dict)
    capabilities: tuple[str, ...] = ()
    required_interfaces: tuple[str, ...] = ()
    optional_capabilities: tuple[str, ...] = ()

    def validate(self) -> None:
        if not _PLUGIN_ID_RE.match(self.plugin_id):
            raise PluginMetadataError("plugin_id is not a valid identifier.")
        if not self.name.strip():
            raise PluginMetadataError("name is required.")
        if not self.strategy_slug or not _SLUG_RE.match(self.strategy_slug):
            raise PluginMetadataError("strategy_slug is invalid.")

        for label, value in (
            ("plugin_version", self.plugin_version),
            ("strategy_version", self.strategy_version),
        ):
            try:
                parse_semver(value)
            except ValueError as exc:
                raise PluginMetadataError(f"{label}: {exc}") from exc

        if not is_contract_compatible(self.contract_version):
            raise PluginMetadataError(
                f"Incompatible contract version {self.contract_version!r}; "
                f"platform supports {PLUGIN_CONTRACT_VERSION}."
            )

        if not isinstance(self.config_schema, Mapping):
            raise PluginMetadataError("config_schema must be an object.")
        if self.config_schema.get("type") not in (None, "object"):
            raise PluginMetadataError("config_schema must describe an object.")

        unknown_caps = set(self.capabilities) - KNOWN_CAPABILITIES
        if unknown_caps:
            raise PluginMetadataError(
                f"Unknown capabilities: {sorted(unknown_caps)}"
            )
        unknown_ifaces = set(self.required_interfaces) - KNOWN_INTERFACES
        if unknown_ifaces:
            raise PluginMetadataError(
                f"Unknown required interfaces: {sorted(unknown_ifaces)}"
            )

        errors = _validate_schema(self.config_schema, dict(self.default_config))
        if errors:
            raise PluginMetadataError(
                "default_config does not satisfy config_schema: " + "; ".join(errors)
            )


@dataclass(frozen=True)
class PluginHealth:
    status: str
    message: str = ""

    @classmethod
    def ok(cls, message: str = "ok") -> "PluginHealth":
        return cls(status=HEALTH_OK, message=message)

    @classmethod
    def degraded(cls, message: str) -> "PluginHealth":
        return cls(status=HEALTH_DEGRADED, message=message)

    @classmethod
    def fail(cls, message: str) -> "PluginHealth":
        return cls(status=HEALTH_FAIL, message=message)


class StrategyPlugin(ABC):
    """Abstract strategy plugin contract (no trading behavior)."""

    def __init__(self) -> None:
        self._context: StrategyContext | None = None
        self._config: dict[str, Any] | None = None
        self._started = False

    @property
    @abstractmethod
    def metadata(self) -> PluginMetadata:
        raise NotImplementedError

    # --- validation ------------------------------------------------------
    def validate_metadata(self) -> None:
        self.metadata.validate()

    def validate_config(self, config: Any) -> list[str]:
        return _validate_schema(self.metadata.config_schema, config)

    # --- lifecycle (contract only) --------------------------------------
    def initialize(self, context: StrategyContext) -> None:
        self._context = context

    def configure(self, config: Mapping[str, Any]) -> None:
        errors = self.validate_config(config)
        if errors:
            raise PluginConfigError(errors)
        self._config = dict(config)

    def on_start(self) -> None:
        # Contract demonstration only. Real execution managers will call this
        # later; it must never place orders or touch brokers here.
        self._started = True

    def on_stop(self) -> None:
        self._started = False

    def reset(self) -> None:
        self._config = None
        self._started = False

    def health(self) -> PluginHealth:
        return PluginHealth.ok()

    def cleanup(self) -> None:
        self._context = None
        self._config = None
        self._started = False

    # --- read-only helpers ----------------------------------------------
    @property
    def is_started(self) -> bool:
        return self._started

    @property
    def current_config(self) -> dict[str, Any] | None:
        return dict(self._config) if self._config is not None else None

    @property
    def context(self) -> StrategyContext | None:
        return self._context

    @property
    def runtime(self) -> StrategyRuntime | None:
        """Optional strategy-owned runtime. Platform invokes it; it owns decisions."""
        return None
