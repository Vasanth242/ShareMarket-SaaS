"""Plugin contract versioning and compatibility checks."""
from __future__ import annotations

import re
from dataclasses import dataclass

PLUGIN_CONTRACT_VERSION = "1.0"

_SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+].*)?$")


@dataclass(frozen=True)
class SemVer:
    major: int
    minor: int
    patch: int


def parse_semver(value: str) -> SemVer:
    match = _SEMVER_RE.match(value or "")
    if not match:
        raise ValueError(f"Invalid semantic version: {value!r}")
    return SemVer(int(match.group(1)), int(match.group(2)), int(match.group(3)))


def parse_contract(value: str) -> tuple[int, int]:
    """Contract versions are ``major.minor`` (an optional patch is ignored)."""
    parts = (value or "").split(".")
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise ValueError(f"Invalid contract version: {value!r}")
    return int(parts[0]), int(parts[1])


def is_contract_compatible(
    declared: str, platform: str = PLUGIN_CONTRACT_VERSION
) -> bool:
    """Compatible when major matches and the plugin's minor <= platform minor."""
    try:
        d_major, d_minor = parse_contract(declared)
        p_major, p_minor = parse_contract(platform)
    except ValueError:
        return False
    return d_major == p_major and d_minor <= p_minor
