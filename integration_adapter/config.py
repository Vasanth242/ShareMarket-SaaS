"""Adapter configuration: source allowlist, output paths, limits.

Nothing here reads secrets. The access-token file is explicitly excluded.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_ST_DIR = Path("/home/trader/STdailytouchzerodha")
DEFAULT_SPOOL_DIR = Path("/var/lib/st-integration")

# Read-only inputs. Each is optional: a missing file is reported, never invented.
ALLOWED_SOURCES = (
    "tool_positions_today.json",
    "broker_duplicate_today.json",
    "closed_trades_today.json",
    "ip_state.json",
)

# Never read. Enforced by name matching below and by OS permissions.
DENIED_SOURCES = (
    "tokens/access_token.json",
    "access_token.json",
    ".env",
    "config.py",
    "trading_config.py",
)

MAX_SOURCE_BYTES = 2_097_152
SCHEMA_VERSION = "1.0"
STRATEGY_ID = "st-daily-touch"
EXECUTION_MODE = "LIVE"
SOURCE_SYSTEM = "st_dailytouchzerodha"


@dataclass(frozen=True)
class AdapterConfig:
    st_dir: Path = DEFAULT_ST_DIR
    spool_dir: Path = DEFAULT_SPOOL_DIR
    source_instance: str = "st-primary"
    interval_seconds: float = 5.0
    max_source_bytes: int = MAX_SOURCE_BYTES
    retain_snapshots: int = 500
    allowed_sources: tuple[str, ...] = field(default_factory=lambda: ALLOWED_SOURCES)

    @classmethod
    def from_env(cls) -> "AdapterConfig":
        return cls(
            st_dir=Path(os.getenv("ST_DIR", str(DEFAULT_ST_DIR))),
            spool_dir=Path(os.getenv("ST_SPOOL_DIR", str(DEFAULT_SPOOL_DIR))),
            source_instance=os.getenv("ST_SOURCE_INSTANCE", "st-primary"),
            interval_seconds=float(os.getenv("ST_ADAPTER_INTERVAL", "5")),
            max_source_bytes=int(os.getenv("ST_ADAPTER_MAX_BYTES", str(MAX_SOURCE_BYTES))),
            retain_snapshots=int(os.getenv("ST_ADAPTER_RETAIN", "500")),
        )

    def source_path(self, name: str) -> Path:
        if name not in self.allowed_sources:
            raise PermissionError(f"Source '{name}' is not allowlisted.")
        if any(denied in str(Path(name)) for denied in DENIED_SOURCES):
            raise PermissionError(f"Source '{name}' is permanently denied.")
        return self.st_dir / name
