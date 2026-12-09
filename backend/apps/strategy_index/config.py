"""Index-avg configuration schema and defaults (from the original constants)."""
from __future__ import annotations

DEFAULT_CONFIG = {
    "marketdata_provider": "index_fixture",
    "spot_instrument_id": "NSE:NIFTY 50",
    "option_exchange": "NFO",
    "option_name": "NIFTY",
    "strike_step": 50,
    "entry_cap_multiplier": 1.05,
    "lots_per_entry": 1,
    "max_attempts_per_side": 2,
    "simultaneous_window_ms": 500,
    "initial_sl_points": 25,
    "t1_points": 25,
    "trail_start_points": 45,
    "trail_step_points": 20,
    "entry_start_time": "09:16",
    "entry_cutoff_time": "15:15",
    "force_exit_time": "15:35",
    "order_timeout_seconds": 8,
    "max_reprices": 3,
    "reprice_interval_seconds": 1.0,
    "poll_interval_seconds": 0.25,
    "tick_size_fallback": 0.05,
    "max_events_per_batch": 500,
}

_TIME = {"type": "string", "pattern": "^([01]\\d|2[0-3]):[0-5]\\d$"}
_POINTS = {"type": "number", "minimum": 0, "maximum": 100000}

CONFIG_SCHEMA = {
    "type": "object",
    "properties": {
        "marketdata_provider": {"type": "string", "minLength": 1},
        "spot_instrument_id": {"type": "string", "minLength": 1},
        "option_exchange": {"type": "string", "minLength": 1},
        "option_name": {"type": "string", "minLength": 1},
        "strike_step": {"type": "integer", "minimum": 1, "maximum": 1000},
        "entry_cap_multiplier": {"type": "number", "minimum": 1.0, "maximum": 5.0},
        "lots_per_entry": {"type": "integer", "minimum": 1, "maximum": 100},
        "max_attempts_per_side": {"type": "integer", "minimum": 1, "maximum": 10},
        "simultaneous_window_ms": {"type": "integer", "minimum": 50, "maximum": 10000},
        "initial_sl_points": _POINTS,
        "t1_points": _POINTS,
        "trail_start_points": _POINTS,
        "trail_step_points": {"type": "number", "minimum": 0.01, "maximum": 10000},
        "entry_start_time": _TIME,
        "entry_cutoff_time": _TIME,
        "force_exit_time": _TIME,
        "order_timeout_seconds": {"type": "number", "minimum": 1, "maximum": 120},
        "max_reprices": {"type": "integer", "minimum": 0, "maximum": 10},
        "reprice_interval_seconds": {"type": "number", "minimum": 0, "maximum": 60},
        "poll_interval_seconds": {"type": "number", "minimum": 0.01, "maximum": 10},
        "tick_size_fallback": {"type": "number", "minimum": 0.001, "maximum": 10},
        "max_events_per_batch": {"type": "integer", "minimum": 1, "maximum": 2000},
    },
    "additionalProperties": False,
}
