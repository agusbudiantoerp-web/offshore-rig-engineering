"""State and signature helpers for preliminary fabrication BOQ invalidation."""
from __future__ import annotations

import hashlib
import json
from typing import Any, MutableMapping


def canonical_fabrication_model_signature(
    joints: list[dict], members: list[dict], profiles: list[dict]
) -> str:
    """Return a deterministic SHA-256 signature for the source geometry and profiles."""
    payload = {"joints": joints, "members": members, "profiles": profiles}
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=str
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def invalidate_fabrication_boq(state: MutableMapping[str, Any]) -> None:
    """Clear every cached BOQ artifact marker after an assignment edit."""
    state["fabrication_boq_result"] = None
    state["fabrication_boq_source_signature"] = None


def invalidate_stale_fabrication_boq(
    state: MutableMapping[str, Any], current_model_signature: str
) -> bool:
    """Invalidate a cached BOQ when its canonical source signature no longer matches."""
    cached_result = state.get("fabrication_boq_result")
    cached_signature = state.get("fabrication_boq_source_signature")
    if cached_result is None:
        return False
    if cached_signature == current_model_signature:
        return False
    invalidate_fabrication_boq(state)
    state["fabrication_stale_model_notice"] = True
    return True
