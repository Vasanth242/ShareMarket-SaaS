"""Read-only Kite market-data service bridge.

The process consumes a protected access-token file, publishes validated quotes
to an atomic JSON state file, and exposes no order methods. ST remains the owner
of authentication and token rotation.
"""
from __future__ import annotations

import json
import os
import signal
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from .providers.kite import KiteTickerStream


class MarketDataService:
    def __init__(
        self,
        *,
        stream: Any,
        state_path: str | Path,
        stale_after_seconds: int = 15,
        now_fn: Callable[[], datetime] | None = None,
    ):
        self.stream = stream
        self.state_path = Path(state_path)
        self.stale_after = max(1, int(stale_after_seconds))
        self.now = now_fn or (lambda: datetime.now(timezone.utc))
        self._quotes: dict[str, dict] = {}
        self._last_event_at: datetime | None = None
        self._error = ""

    def start(self) -> None:
        self.stream.on_event(self._on_event)
        self.stream.start()
        self._publish()

    def stop(self) -> None:
        self.stream.stop()
        self._publish()

    def _on_event(self, event) -> None:
        self._last_event_at = self.now()
        self._quotes[event.instrument_id] = {
            "instrument_id": event.instrument_id,
            "timestamp": event.timestamp.isoformat(),
            "last_price": str(event.last_price),
            "best_bid": str(event.best_bid) if event.best_bid is not None else None,
            "best_ask": str(event.best_ask) if event.best_ask is not None else None,
            "volume": str(event.volume) if event.volume is not None else None,
            "source": event.source,
            "is_synthetic": event.is_synthetic,
        }
        self._publish()

    def _health(self) -> dict:
        age = (
            max(0.0, (self.now() - self._last_event_at).total_seconds())
            if self._last_event_at is not None
            else None
        )
        stream_health = self.stream.health()
        return {
            "status": stream_health.get("status", "UNKNOWN"),
            "connected": bool(stream_health.get("connected", False)),
            "fresh": age is not None and age <= self.stale_after,
            "last_event_age_seconds": int(age) if age is not None else None,
            "subscriptions": len(self.stream.subscriptions()),
            "error": self._error or stream_health.get("last_error", ""),
        }

    def _publish(self) -> None:
        payload = {
            "updated_at": self.now().isoformat(),
            "stale": not self._health()["fresh"],
            "health": self._health(),
            "quotes": self._quotes,
        }
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_name(self.state_path.name + ".tmp")
        temporary.write_text(json.dumps(payload, default=str), encoding="utf-8")
        os.replace(temporary, self.state_path)


def load_access_token(path: str | Path) -> str:
    """Read an access token without logging any file contents."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RuntimeError("market-data access token file is unreadable") from exc
    token = data.get("access_token") if isinstance(data, dict) else None
    if not token:
        raise RuntimeError("market-data access token is missing")
    return str(token)


def build_stream_from_env() -> tuple[KiteTickerStream, dict]:
    api_key = os.environ.get("MARKETDATA_KITE_API_KEY", "")
    token_file = os.environ.get("MARKETDATA_ACCESS_TOKEN_FILE", "")
    raw_tokens = os.environ.get("MARKETDATA_INSTRUMENT_TOKENS", "{}")
    if not api_key or not token_file:
        raise RuntimeError("MARKETDATA_KITE_API_KEY and MARKETDATA_ACCESS_TOKEN_FILE are required")
    try:
        tokens = {int(key): str(value) for key, value in json.loads(raw_tokens).items()}
    except (TypeError, ValueError, AttributeError) as exc:
        raise RuntimeError("MARKETDATA_INSTRUMENT_TOKENS is invalid") from exc
    if not tokens:
        raise RuntimeError("MARKETDATA_INSTRUMENT_TOKENS is empty")
    stream = KiteTickerStream(
        api_key=api_key,
        access_token=load_access_token(token_file),
        token_symbols=tokens,
        stale_after_seconds=int(os.environ.get("MARKETDATA_STALE_AFTER", "15")),
    )
    return stream, tokens


def run_from_env() -> None:
    stream, tokens = build_stream_from_env()
    service = MarketDataService(
        stream=stream,
        state_path=os.environ.get("MARKETDATA_STATE_FILE", "/var/lib/sharemarket-marketdata/latest.json"),
        stale_after_seconds=int(os.environ.get("MARKETDATA_STALE_AFTER", "15")),
    )
    stop = False

    def _term(signum, frame):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)
    stream.subscribe(list(tokens.values()))
    service.start()
    try:
        while not stop:
            time.sleep(1)
    finally:
        service.stop()
