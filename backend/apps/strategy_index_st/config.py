"""Index-ST plugin configuration and trusted registration metadata."""
from __future__ import annotations

PLUGIN_ID = "index-st-paper"
STRATEGY_SLUG = "index-st-paper"
STRATEGY_NAME = "Index-ST V3.4"
RUNTIME_VERSION = "V3.4"

DEFAULT_CONFIG = {
    "trading_mode": "PAPER",
    "allow_live_orders": False,
    "telemetry_glob": "*.jsonl",
}

CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "trading_mode": {"type": "string", "enum": ["PAPER"]},
        "allow_live_orders": {"type": "boolean", "enum": [False]},
        "telemetry_glob": {"type": "string", "minLength": 1},
    },
    "required": ["trading_mode", "allow_live_orders"],
    "additionalProperties": False,
}
