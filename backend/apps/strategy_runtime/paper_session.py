"""Deterministic multi-strategy paper session runner.

Runs tasks sequentially in the given order. No threads, scheduler, broker or live
execution. A failure in one instance is isolated and returned; later tasks still run.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from apps.audit.services import record as audit_record
from apps.instances import services as instance_services
from apps.plugins.runtime import get_runtime


@dataclass(frozen=True)
class PaperTask:
    kind: str  # "st" | "index"
    instance: Any
    at: datetime | None = None
    events: list = field(default_factory=list)
    clock: datetime | None = None
    flush: bool = True


def _dispatch(task: PaperTask) -> dict:
    if task.kind == "st":
        if task.at is None:
            raise ValueError("ST tasks require 'at'.")
        command = {"action": "step", "at": task.at}
    elif task.kind == "index":
        command = {
            "action": "replay",
            "events": list(task.events),
            "clock": task.clock,
            "flush": task.flush,
        }
    else:
        raise ValueError(f"Unknown paper task kind: {task.kind!r}")
    return get_runtime(task.instance.plugin_id).run(task.instance, command)


def run_paper_session(tasks: list[PaperTask]) -> list[dict]:
    results: list[dict] = []
    for task in tasks:
        try:
            from apps.risk.daily_loss import ensure_daily_snapshot

            ensure_daily_snapshot(task.instance.user)
        except Exception:
            # Entries fail closed later if the baseline cannot be established.
            pass
        try:
            result = _dispatch(task)
            results.append(
                {
                    "kind": task.kind,
                    "instance_id": str(task.instance.pk),
                    "ok": True,
                    "health": result.get("health"),
                    "actions": result.get("actions", []),
                }
            )
        except Exception as exc:
            # Strategy wrappers normally set health/audit; this is the safety net for
            # failures before/outside those wrappers. Never suppress silently.
            try:
                instance_services.set_health(
                    task.instance, "FAIL", f"paper session error: {exc}"[:200]
                )
            except Exception:
                pass
            try:
                audit_record(
                    event="paper.session_error",
                    actor=task.instance.user,
                    user=task.instance.user,
                    resource_type="StrategyInstance",
                    resource_id=str(task.instance.pk),
                    outcome="ERROR",
                    reason=str(exc),
                    metadata={"kind": task.kind},
                )
            except Exception:
                pass
            results.append(
                {
                    "kind": task.kind,
                    "instance_id": str(task.instance.pk),
                    "ok": False,
                    "health": "FAIL",
                    "error": str(exc),
                    "actions": [],
                }
            )
    return results
