"""Read-only broker/local reconciliation snapshot builder."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional


class ReconcileError(RuntimeError):
    pass


def canonical(value: Dict[str, Any]) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def _load_export(export_dir: Path) -> Dict[str, Any]:
    manifest_path = export_dir / "export-manifest.json"
    if not manifest_path.is_file():
        raise ReconcileError("export_manifest_missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not manifest.get("complete"):
        raise ReconcileError("export_incomplete")
    for item in manifest.get("files", []):
        path = export_dir / item["name"]
        if not path.is_file():
            raise ReconcileError("export_file_missing")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != item["sha256"]:
            raise ReconcileError("export_checksum")
    return manifest


def build_snapshot(
    *,
    export_dir: Path,
    broker,
    account_ref: str,
    key: bytes,
    key_id: str,
    output: Path,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    manifest = _load_export(export_dir)
    positions = broker.positions()
    orders = broker.orders()
    if not isinstance(positions, list) or not isinstance(orders, list):
        raise ReconcileError("broker_state_invalid")
    strategy_path = export_dir / "tool_positions_today.json"
    try:
        strategy = json.loads(strategy_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReconcileError("strategy_state_invalid") from exc

    snapshot = {
        "snapshot_id": uuid.uuid4().hex,
        "export_id": manifest["export_id"],
        "created_at": now.isoformat(),
        "expires_at": now.replace(microsecond=0).isoformat(),
        "account_ref": account_ref,
        "positions": positions,
        "orders": orders,
        "strategy_positions": strategy,
        "key_id": key_id,
        "provenance": "broker_read_only",
    }
    # Expiry is deliberately short; the agent enforces freshness.
    from datetime import timedelta

    snapshot["expires_at"] = (now + timedelta(seconds=60)).isoformat()
    digest = hashlib.sha256(canonical(snapshot)).hexdigest()
    signature = hmac.new(
        key,
        f"{key_id}|{digest}".encode("ascii"),
        hashlib.sha256,
    ).hexdigest()
    signed = {**snapshot, "signature": signature}
    output.parent.mkdir(parents=True, exist_ok=True)
    temp = output.with_name(output.name + f".{uuid.uuid4().hex}.tmp")
    with temp.open("w", encoding="utf-8") as handle:
        json.dump(signed, handle, sort_keys=True, separators=(",", ":"))
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temp, output)
    return signed


def verify_snapshot(
    snapshot: Dict[str, Any],
    *,
    key: bytes,
    key_id: str,
    approved_account: str,
    seen: Optional[set] = None,
    now: Optional[datetime] = None,
) -> None:
    """Verify signature, account, freshness and replay before control use."""
    now = now or datetime.now(timezone.utc)
    if snapshot.get("key_id") != key_id:
        raise ReconcileError("wrong_key")
    if snapshot.get("account_ref") != approved_account:
        raise ReconcileError("wrong_account")
    try:
        expires = datetime.fromisoformat(str(snapshot["expires_at"]))
    except (KeyError, ValueError):
        raise ReconcileError("bad_expiry")
    if expires.tzinfo is None or expires <= now:
        raise ReconcileError("expired")
    supplied = str(snapshot.get("signature") or "")
    body = {k: v for k, v in snapshot.items() if k != "signature"}
    digest = hashlib.sha256(canonical(body)).hexdigest()
    expected = hmac.new(
        key, f"{key_id}|{digest}".encode("ascii"), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected, supplied):
        raise ReconcileError("bad_signature")
    snapshot_id = str(snapshot.get("snapshot_id") or "")
    if not snapshot_id:
        raise ReconcileError("missing_snapshot_id")
    if seen is not None:
        if snapshot_id in seen:
            raise ReconcileError("replay")
        seen.add(snapshot_id)
