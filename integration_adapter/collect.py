"""Adapter entry point.

One read-only pass per invocation. Intended to be driven by a systemd timer (not a
long-lived thread) so it cannot accumulate state or interfere with ST.

Usage:
    python -m integration_adapter.collect           # one pass
    python -m integration_adapter.collect --once    # explicit alias
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
import uuid
from datetime import datetime, timezone

from .config import ALLOWED_SOURCES, AdapterConfig
from .publish import PublicationError, next_sequence, prune, publish
from .snapshot import build_snapshot
from .sources import read_source

logger = logging.getLogger("st_integration_adapter")


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def collect(config: AdapterConfig) -> dict:
    """Read allowlisted sources and publish exactly one snapshot."""
    sources = {}
    for name in ALLOWED_SOURCES:
        try:
            path = config.source_path(name)
        except PermissionError as exc:
            logger.warning("Skipping denied source %s: %s", name, exc)
            sources[name] = None
            continue
        sources[name] = read_source(path, max_bytes=config.max_source_bytes)

    sequence = next_sequence(config.spool_dir)
    payload = build_snapshot(
        snapshot_id=str(uuid.uuid4()),
        sequence=sequence,
        source_instance=config.source_instance,
        sources=sources,
        captured_at=datetime.now(tz=timezone.utc),
    )
    path, digest = publish(config.spool_dir, payload)
    removed = prune(config.spool_dir, config.retain_snapshots)
    logger.info(
        "Published snapshot seq=%s positions=%s degraded=%s file=%s sha256=%s pruned=%s",
        sequence,
        len(payload["positions"]),
        len(payload["degraded"]),
        path.name,
        digest[:12],
        removed,
    )
    return {
        "sequence": sequence,
        "path": str(path),
        "sha256": digest,
        "positions": len(payload["positions"]),
        "degraded": payload["degraded"],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read-only ST integration adapter.")
    parser.add_argument("--once", action="store_true", help="Run a single collection pass.")
    parser.add_argument("--json", action="store_true", help="Print the result as JSON.")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    configure_logging(args.log_level)
    config = AdapterConfig.from_env()
    try:
        result = collect(config)
    except PublicationError as exc:
        logger.error("Publication failed: %s", exc)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
