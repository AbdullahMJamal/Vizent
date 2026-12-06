"""Request-scoped store identity — tools read this; never invent a store."""

from __future__ import annotations

from contextvars import ContextVar
from typing import Any

DEMO_STORE_ID = "store-demo-lahore"

_store_id: ContextVar[str | None] = ContextVar("vizent_store_id", default=None)
_workspace: ContextVar[str | None] = ContextVar("vizent_workspace", default=None)


def set_store_context(*, store_id: str, workspace: str | None = None) -> None:
    _store_id.set(store_id)
    if workspace:
        _workspace.set(workspace)
    elif store_id == DEMO_STORE_ID:
        _workspace.set("demo")
    else:
        _workspace.set("store")


def clear_store_context() -> None:
    _store_id.set(None)
    _workspace.set(None)


def current_store_id() -> str | None:
    return _store_id.get()


def current_workspace() -> str:
    ws = _workspace.get()
    if ws:
        return ws
    sid = _store_id.get()
    if sid == DEMO_STORE_ID:
        return "demo"
    return "store" if sid else "unknown"


def require_store_id() -> str:
    sid = current_store_id()
    if not sid:
        # Safe default only for scripts/tests without HTTP context — not for HTTP.
        return DEMO_STORE_ID
    return sid


def belongs_to_store(doc: dict[str, Any] | None, store_id: str | None = None) -> bool:
    """Demo store may see legacy rows with no store_id; real stores only their own."""
    if doc is None:
        return False
    sid = store_id or require_store_id()
    doc_sid = doc.get("store_id")
    if sid == DEMO_STORE_ID:
        return doc_sid in (None, "", DEMO_STORE_ID)
    return doc_sid == sid


def with_store_fields(data: dict[str, Any], *, is_demo: bool | None = None) -> dict[str, Any]:
    sid = require_store_id()
    out = {**data, "store_id": sid}
    if is_demo is None:
        out["is_demo"] = sid == DEMO_STORE_ID
    else:
        out["is_demo"] = is_demo
    return out
