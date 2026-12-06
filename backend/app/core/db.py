"""Firestore client helpers."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.firebase import get_db


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def doc_id(collection: str, id_: str) -> str:
    return f"{collection}/{id_}"


def set_doc(collection: str, id_: str, data: dict[str, Any], merge: bool = True) -> None:
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    payload = {**data, "updated_at": utcnow().isoformat()}
    if not merge:
        payload.setdefault("created_at", utcnow().isoformat())
    db.collection(collection).document(id_).set(payload, merge=merge)


def get_doc(collection: str, id_: str) -> dict[str, Any] | None:
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    snap = db.collection(collection).document(id_).get()
    if not snap.exists:
        return None
    return {"id": snap.id, **snap.to_dict()}


def query_collection(collection: str, limit: int = 500) -> list[dict[str, Any]]:
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    docs = db.collection(collection).limit(limit).stream()
    return [{"id": d.id, **d.to_dict()} for d in docs]


def query_for_store(collection: str, store_id: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
    """List docs visible to a store. Demo may see legacy rows with no store_id."""
    from app.core.store_ctx import DEMO_STORE_ID, belongs_to_store, require_store_id

    sid = store_id or require_store_id()
    # Prefer indexed filter when not demo (legacy unscoped rows stay demo-only)
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    if sid != DEMO_STORE_ID:
        try:
            docs = list(db.collection(collection).where("store_id", "==", sid).limit(limit).stream())
            return [{"id": d.id, **d.to_dict()} for d in docs]
        except Exception:  # noqa: BLE001 — fall back to client filter if index missing
            pass
    rows = query_collection(collection, limit=limit)
    return [r for r in rows if belongs_to_store(r, sid)]


def batch_set(writes: list[tuple[str, str, dict[str, Any]]], merge: bool = True) -> int:
    """Commit many set() ops in chunks of 400."""
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    count = 0
    chunk: list[tuple[str, str, dict[str, Any]]] = []
    for item in writes:
        chunk.append(item)
        if len(chunk) >= 400:
            batch = db.batch()
            for coll, id_, data in chunk:
                payload = {**data, "updated_at": utcnow().isoformat()}
                batch.set(db.collection(coll).document(id_), payload, merge=merge)
            batch.commit()
            count += len(chunk)
            chunk = []
    if chunk:
        batch = db.batch()
        for coll, id_, data in chunk:
            payload = {**data, "updated_at": utcnow().isoformat()}
            batch.set(db.collection(coll).document(id_), payload, merge=merge)
        batch.commit()
        count += len(chunk)
    return count


def delete_doc(collection: str, id_: str) -> None:
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    db.collection(collection).document(id_).delete()


def delete_collection(collection: str, batch_size: int = 200) -> int:
    """Dangerous — only used by re-seed when explicitly requested."""
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    deleted = 0
    coll = db.collection(collection)
    while True:
        docs = list(coll.limit(batch_size).stream())
        if not docs:
            break
        batch = db.batch()
        for d in docs:
            batch.delete(d.reference)
        batch.commit()
        deleted += len(docs)
    return deleted


def delete_where_demo(collection: str, batch_size: int = 200) -> int:
    """Delete documents labelled is_demo=True (demo re-seed hygiene)."""
    db = get_db()
    if db is None:
        raise RuntimeError("Firestore not initialized")
    deleted = 0
    coll = db.collection(collection)
    while True:
        docs = list(coll.where("is_demo", "==", True).limit(batch_size).stream())
        if not docs:
            break
        batch = db.batch()
        for d in docs:
            batch.delete(d.reference)
        batch.commit()
        deleted += len(docs)
        if len(docs) < batch_size:
            break
    return deleted
