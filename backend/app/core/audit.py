"""Audit trail — every tool writes here."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from app.core.db import set_doc, utcnow, get_doc


def make_idempotency_key(*parts: str) -> str:
    raw = "|".join(parts)
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def already_done(idempotency_key: str) -> dict[str, Any] | None:
    return get_doc("idempotency_keys", idempotency_key)


def mark_done(idempotency_key: str, result: dict[str, Any]) -> None:
    set_doc(
        "idempotency_keys",
        idempotency_key,
        {"result": result, "completed_at": utcnow().isoformat()},
        merge=False,
    )


def log_agent_run(
    *,
    agent: str,
    action: str,
    inputs: dict[str, Any],
    outputs: dict[str, Any],
    reason: str = "",
    actor: str = "system",
    level: str = "business",
) -> str:
    run_id = str(uuid.uuid4())
    try:
        from app.core.store_ctx import with_store_fields

        set_doc(
            "agent_runs",
            run_id,
            with_store_fields(
                {
                    "agent": agent,
                    "action": action,
                    "inputs": inputs,
                    "outputs": outputs,
                    "reason": reason,
                    "actor": actor,
                    "level": level,  # business | technical
                    "timestamp": utcnow().isoformat(),
                }
            ),
            merge=False,
        )
    except Exception:  # noqa: BLE001 — never fail the user path on audit write
        pass
    return run_id
