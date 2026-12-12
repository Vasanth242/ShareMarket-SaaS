"""Control-agent entrypoint. The installer supplies role/config/key paths."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .agent import (
    AgentConfig,
    ControlAgent,
    NonceStore,
    PAPER_ACTIONS,
    ST_ACTIONS,
    serve_unix_socket,
)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--role", choices=["st", "paper"], required=True)
    parser.add_argument("--socket", required=True)
    parser.add_argument("--key-file", required=True)
    parser.add_argument("--nonce-db", required=True)
    parser.add_argument("--group-gid", type=int, default=None)
    parser.add_argument("--systemctl", default="/bin/systemctl")
    args = parser.parse_args(argv)
    key = Path(args.key_file).read_bytes().strip()
    if len(key) < 32:
        raise SystemExit("agent key must be at least 32 bytes")
    config = AgentConfig(
        args.role,
        ST_ACTIONS if args.role == "st" else PAPER_ACTIONS,
        systemctl=args.systemctl,
    )
    store = NonceStore(args.nonce_db)
    serve_unix_socket(
        ControlAgent(config, key, store),
        args.socket,
        group_gid=args.group_gid,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
