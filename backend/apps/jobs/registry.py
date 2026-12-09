"""In-process task registry (backend-agnostic)."""
from __future__ import annotations

from typing import Any, Callable

TaskCallable = Callable[..., Any]

_registry: dict[str, TaskCallable] = {}


def register_task(name: str) -> Callable[[TaskCallable], TaskCallable]:
    def decorator(func: TaskCallable) -> TaskCallable:
        _registry[name] = func
        return func

    return decorator


def get_task(name: str) -> TaskCallable:
    try:
        return _registry[name]
    except KeyError as exc:
        raise KeyError(f"Unknown task: {name}") from exc


def registered_tasks() -> list[str]:
    return sorted(_registry)


def clear_registry() -> None:
    """Test helper."""
    _registry.clear()
