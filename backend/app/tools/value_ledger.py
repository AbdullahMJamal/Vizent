"""Value Ledger — real computed PKR caught / saved from demo & live records."""

from __future__ import annotations

import uuid
from typing import Any

from app.core.audit import log_agent_run
from app.core.db import query_for_store, set_doc, utcnow
from app.core.store_ctx import current_workspace, with_store_fields


MINUTES_PER_INVOICE_ASSUMPTION = 12  # labelled assumption in UI


def record_ledger_entry(
    *,
    kind: str,
    amount_pkr: float,
    source_refs: dict[str, Any],
    explanation: str,
) -> dict[str, Any]:
    if amount_pkr <= 0:
        return {"skipped": True, "reason": "non_positive"}
    entry_id = f"VL-{uuid.uuid4().hex[:10].upper()}"
    doc = with_store_fields(
        {
            "kind": kind,
            "amount_pkr": round(amount_pkr, 2),
            "source_refs": source_refs,
            "explanation": explanation,
            "created_at": utcnow().isoformat(),
        }
    )
    set_doc("value_ledger", entry_id, doc, merge=False)
    log_agent_run(
        agent="reporting",
        action="value_ledger_entry",
        inputs={"kind": kind, "amount_pkr": amount_pkr},
        outputs={"entry_id": entry_id},
        reason=explanation,
    )
    return {"id": entry_id, **doc}


def record_from_match_exceptions(invoice_id: str, match: dict[str, Any]) -> list[dict[str, Any]]:
    """When match finds money errors, book provisional ledger (confirmed on claim/approve)."""
    created = []
    for ex in match.get("exceptions") or []:
        et = ex.get("type")
        # Amounts are refined on claim draft; here we only flag kinds for transparency
        if et in ("PRICE_MISMATCH", "PRICE_INCREASE", "SHORT_DELIVERY", "ARITHMETIC_ERROR"):
            created.append(
                {
                    "provisional": True,
                    "type": et,
                    "invoice_id": invoice_id,
                    "explanation": ex.get("explanation"),
                }
            )
    return created


def snapshot() -> dict[str, Any]:
    entries = query_for_store("value_ledger", limit=500)
    entries.sort(key=lambda e: e.get("created_at", ""), reverse=True)

    by_kind: dict[str, float] = {}
    for e in entries:
        k = str(e.get("kind") or "other")
        by_kind[k] = by_kind.get(k, 0) + float(e.get("amount_pkr") or 0)

    overcharges = by_kind.get("overcharge_caught", 0) + by_kind.get("claim_recovered", 0)
    total_caught = sum(float(e.get("amount_pkr") or 0) for e in entries)

    invoices = query_for_store("invoices", limit=200)
    processed = [i for i in invoices if i.get("status") in ("needs_review", "matched", "posted")]
    time_saved_min = len(processed) * MINUTES_PER_INVOICE_ASSUMPTION

    pos = query_for_store("purchase_orders", limit=200)
    restock_pos = [
        p
        for p in pos
        if p.get("created_by_agent") == "replenishment" and p.get("status") in ("sent", "received", "closed")
    ]

    return {
        "total_pkr_caught": round(total_caught, 2),
        "by_kind": {k: round(v, 2) for k, v in by_kind.items()},
        "entries": entries[:50],
        "assumptions": {
            "minutes_per_invoice": MINUTES_PER_INVOICE_ASSUMPTION,
            "time_saved_minutes_estimate": time_saved_min,
            "label": "Time saved is an estimate (minutes_per_invoice × invoices reviewed)",
        },
        "stockouts_acted": len(restock_pos),
        "overcharge_and_claims_pkr": round(overcharges, 2),
        "is_demo": current_workspace() == "demo",
        "empty": len(entries) == 0 and len(invoices) == 0,
    }
