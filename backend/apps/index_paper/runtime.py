"""Restricted runtime manager for the original Index-avg PAPER runner."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.utils import timezone as dj_timezone

from apps.audit.services import record

from .models import (
    IndexPaperManualCloseRequest,
    IndexPaperRuntimeState,
)

STALE_AFTER = 60


class RuntimeBlocked(RuntimeError):
    pass


def _systemd_managed() -> bool:
    return bool(getattr(settings, "INDEX_AVG_MANAGED_BY_SYSTEMD", False))


def _block_if_systemd_managed() -> None:
    if _systemd_managed():
        raise RuntimeBlocked(
            "Index-avg PAPER is systemd-managed; use the restricted PAPER control agent"
        )


def _state() -> IndexPaperRuntimeState:
    state, _ = IndexPaperRuntimeState.objects.get_or_create(name="index-avg-paper")
    email = str(getattr(settings, "INDEX_PAPER_OWNER_EMAIL", "") or "").strip()
    if state.owner_id is None and email:
        User = get_user_model()
        owner = User.objects.filter(email__iexact=email).first() or User.objects.filter(
            username__iexact=email
        ).first()
        if owner is not None:
            state.owner = owner
            state.save(update_fields=["owner", "updated_at"])
    return state


def _status_path() -> Path:
    return Path(
        getattr(settings, "INDEX_AVG_RUNTIME_STATUS", "data/index-avg-runtime.json")
    )


def _control_dir() -> Path:
    return Path(getattr(settings, "INDEX_AVG_CONTROL_DIR", "data/index-avg-control"))


def _read_status_file() -> dict:
    path = _status_path()
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_status_file(status: str, *, pid: int | None = None, error: str = "") -> None:
    path = _status_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "status": status,
        "pid": pid,
        "heartbeat_at": dj_timezone.now().isoformat(),
        "error": error[:255],
    }
    temp = path.with_name(path.name + f".{os.getpid()}.tmp")
    temp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(temp, path)


def _pid_alive(pid: int | None) -> bool:
    if not pid:
        return False
    if os.name == "nt":
        import ctypes

        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        handle = ctypes.windll.kernel32.OpenProcess(
            PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid)
        )
        if not handle:
            return False
        try:
            exit_code = ctypes.c_ulong()
            if not ctypes.windll.kernel32.GetExitCodeProcess(
                handle, ctypes.byref(exit_code)
            ):
                return False
            return exit_code.value == 259  # STILL_ACTIVE
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def status() -> IndexPaperRuntimeState:
    state = _state()
    file_status = _read_status_file()
    if not file_status:
        if state.status in (
            IndexPaperRuntimeState.Status.RUNNING,
            IndexPaperRuntimeState.Status.STARTING,
        ):
            state.status = IndexPaperRuntimeState.Status.RECOVERY_REQUIRED
            state.last_error = "runtime status file is missing"
            state.save()
        return state
    file_pid = file_status.get("pid")
    file_status_name = str(file_status.get("status") or "").upper()
    if file_status_name == "RUNNING" and file_pid and not _pid_alive(int(file_pid)):
        state.status = IndexPaperRuntimeState.Status.RECOVERY_REQUIRED
        state.pid = int(file_pid)
        state.last_error = "runner process is no longer alive"
    elif file_status_name in ("STOPPED", "FAILED", "STARTING", "STOPPING", "RECOVERY_REQUIRED"):
        state.status = file_status_name
        state.pid = file_pid
        state.last_error = str(file_status.get("error") or "")[:255]
    elif file_status_name == "RUNNING":
        heartbeat = file_status.get("heartbeat_at")
        try:
            beat = datetime.fromisoformat(str(heartbeat).replace("Z", "+00:00"))
            age = (datetime.now(timezone.utc) - beat).total_seconds()
        except (TypeError, ValueError):
            age = None
        if age is not None and age > STALE_AFTER:
            state.status = IndexPaperRuntimeState.Status.RECOVERY_REQUIRED
            state.last_error = "runner heartbeat is stale"
            state.pid = file_pid
        else:
            state.status = IndexPaperRuntimeState.Status.RUNNING
            state.pid = file_pid
            state.last_heartbeat_at = dj_timezone.now()
            state.last_error = ""
    state.save()
    return state


def _command() -> list[str]:
    source = getattr(settings, "INDEX_AVG_SOURCE_DIR", "")
    if not source:
        raise RuntimeBlocked("INDEX_AVG_SOURCE_DIR is not configured")
    python = getattr(settings, "INDEX_AVG_PYTHON", "") or sys.executable
    return [python, "-m", "original_plugin.main"]


def _env() -> dict:
    env = os.environ.copy()
    env.update(
        {
            "INDEX_AVG_SOURCE_DIR": getattr(settings, "INDEX_AVG_SOURCE_DIR", ""),
            "INDEX_AVG_CONFIG": getattr(settings, "INDEX_AVG_CONFIG", "config.json"),
            "INDEX_AVG_DB": getattr(settings, "INDEX_AVG_DB", "data/trading.db"),
            "INDEX_AVG_TELEMETRY": getattr(
                settings, "INDEX_AVG_TELEMETRY", "data/index-paper-telemetry.jsonl"
            ),
            "INDEX_AVG_RUNTIME_STATUS": str(_status_path()),
            "INDEX_AVG_CONTROL_DIR": str(_control_dir()),
            "INDEX_PAPER_FEED_SOCKET": getattr(
                settings, "INDEX_PAPER_FEED_SOCKET", "/run/index-paper/feed.sock"
            ),
            "INDEX_AVG_DETERMINISTIC_REPLAY": (
                "1" if getattr(settings, "INDEX_AVG_DETERMINISTIC_REPLAY", False) else "0"
            ),
        }
    )
    return env


def _signal_group(pid: int, sig) -> None:
    if hasattr(os, "killpg"):
        try:
            os.killpg(pid, sig)
            return
        except OSError:
            pass
    os.kill(pid, sig)


def start(*, actor=None) -> IndexPaperRuntimeState:
    _block_if_systemd_managed()
    state = status()
    if _pid_alive(state.pid):
        raise RuntimeBlocked("Index-avg PAPER runner is already running")
    if state.status in (
        IndexPaperRuntimeState.Status.RUNNING,
        IndexPaperRuntimeState.Status.STARTING,
    ):
        raise RuntimeBlocked("Index-avg PAPER runner is already starting or running")
    command = _command()
    cwd = getattr(settings, "INDEX_AVG_RUNNER_CWD", "") or getattr(
        settings, "INDEX_AVG_SOURCE_DIR", ""
    )
    _control_dir().mkdir(parents=True, exist_ok=True)
    _status_path().parent.mkdir(parents=True, exist_ok=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd or None,
            env=_env(),
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as exc:
        state.status = IndexPaperRuntimeState.Status.FAILED
        state.last_error = str(exc)[:255]
        state.save()
        record(
            event="index_paper.runtime.start_failed",
            actor=actor,
            resource_type="index_paper_runtime",
            resource_id=state.name,
            outcome="FAILED",
            reason=str(exc),
        )
        raise
    state.status = IndexPaperRuntimeState.Status.STARTING
    state.pid = process.pid
    state.last_started_at = dj_timezone.now()
    state.last_error = ""
    state.save()
    _write_status_file("STARTING", pid=process.pid)
    record(
        event="index_paper.runtime.started",
        actor=actor,
        resource_type="index_paper_runtime",
        resource_id=state.name,
        metadata={"pid": process.pid},
    )
    return state


def stop(*, actor=None) -> IndexPaperRuntimeState:
    _block_if_systemd_managed()
    state = status()
    pid = state.pid or _read_status_file().get("pid")
    if pid and _pid_alive(int(pid)):
        try:
            _signal_group(int(pid), signal.SIGTERM)
        except OSError:
            pass
        deadline = time.time() + float(
            getattr(settings, "INDEX_AVG_SHUTDOWN_TIMEOUT", 10)
        )
        while time.time() < deadline and _pid_alive(int(pid)):
            time.sleep(0.2)
        if _pid_alive(int(pid)):
            try:
                _signal_group(int(pid), signal.SIGKILL)
            except OSError:
                pass
            state.status = IndexPaperRuntimeState.Status.FAILED
            state.last_error = "runner did not stop within timeout"
        else:
            state.status = IndexPaperRuntimeState.Status.STOPPED
    else:
        state.status = IndexPaperRuntimeState.Status.STOPPED
    state.pid = None
    state.last_stopped_at = dj_timezone.now()
    state.save()
    _write_status_file("STOPPED", pid=None)
    record(
        event="index_paper.runtime.stopped",
        actor=actor,
        resource_type="index_paper_runtime",
        resource_id=state.name,
        outcome=(
            "SUCCESS"
            if state.status == IndexPaperRuntimeState.Status.STOPPED
            else "FAILED"
        ),
    )
    return state


def restart(*, actor=None) -> IndexPaperRuntimeState:
    stop(actor=actor)
    return start(actor=actor)


def enqueue_manual_close(request: IndexPaperManualCloseRequest) -> bool:
    state = status()
    if state.status != IndexPaperRuntimeState.Status.RUNNING:
        return False
    payload = {
        "action": "manual_close",
        "request_id": str(request.id),
        "position_id": request.position_id,
        "index_name": request.position_id.split(":")[1]
        if ":" in request.position_id
        else "",
        "price": str(request.price),
        "when": dj_timezone.now().isoformat(),
        "operator": request.operator.email if request.operator else "",
        "reason": request.reason,
    }
    path = _control_dir() / f"cmd-{request.id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(temp, path)
    return True


def sync_manual_close_results() -> int:
    updated = 0
    for path in sorted(_control_dir().glob("result-*.json")):
        try:
            result = json.loads(path.read_text(encoding="utf-8"))
            request_id = result.get("request_id")
            request = IndexPaperManualCloseRequest.objects.filter(pk=request_id).first()
            if request and request.status == IndexPaperManualCloseRequest.Status.PENDING_RUNTIME:
                request.status = (
                    IndexPaperManualCloseRequest.Status.COMPLETED
                    if result.get("status") == "COMPLETED"
                    else IndexPaperManualCloseRequest.Status.FAILED
                )
                request.result = result
                request.completed_at = dj_timezone.now()
                request.save()
                record(
                    event="index_paper.manual_close.completed"
                    if request.status == IndexPaperManualCloseRequest.Status.COMPLETED
                    else "index_paper.manual_close.failed",
                    actor=request.operator,
                    resource_type="index_paper_position",
                    resource_id=request.position_id,
                    outcome="SUCCESS"
                    if request.status == IndexPaperManualCloseRequest.Status.COMPLETED
                    else "FAILED",
                    metadata={"request_id": str(request.id), "result": result},
                )
                updated += 1
            path.unlink()
        except Exception:
            continue
    return updated
