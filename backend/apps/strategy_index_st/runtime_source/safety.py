"""Fail-closed PAPER safety validation. No strategy calculations live here."""
from __future__ import annotations


def validate_paper_safety(cfg):
    if cfg.get("trading_mode") != "PAPER":
        raise SystemExit("SAFETY STOP: trading_mode must be exactly 'PAPER'.")
    if cfg.get("allow_live_orders") is not False:
        raise SystemExit("SAFETY STOP: allow_live_orders must be exactly false.")
    return True
