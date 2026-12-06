"""Verifier agent tools — read-only + create_exception only."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.core.audit import log_agent_run
from app.core.db import query_for_store
from app.core.store_ctx import current_workspace
from app.tools.inventory import get_inventory
from app.tools.receiving import create_exception, list_exceptions


def control_tower_snapshot() -> dict[str, Any]:
    inv = get_inventory()
    stock_value = round(sum(float(i.get("stock_qty", 0)) * float(i.get("list_price", 0)) for i in inv), 2)
    stockout = sum(1 for i in inv if i.get("status") == "stockout_risk")
    pos = query_for_store("purchase_orders")
    open_pos = [p for p in pos if p.get("status") in ("draft", "sent", "pending_approval")]
    pays = query_for_store("payables")
    today = date.today().isoformat()
    overdue = [p for p in pays if p.get("status") == "open" and p.get("due_date", "") < today]
    ex = list_exceptions("open")
    action_ex = [e for e in ex if e.get("severity") == "action_required"]
    approvals = [a for a in query_for_store("approvals") if a.get("status") == "pending"]

    return {
        "strip": {
            "stock_value": stock_value,
            "stockout_risk": stockout,
            "open_pos": len(open_pos),
            "overdue_payables": len(overdue),
            "exceptions_action": len(action_ex),
            "pending_approvals": len(approvals),
        },
        "exceptions": ex,
        "status_vocabulary": [
            "Healthy",
            "Attention needed",
            "Action required",
            "Processing",
            "Waiting for approval",
            "Failed",
            "Unknown or stale",
        ],
        "is_demo": current_workspace() == "demo",
        "empty": len(inv) == 0 and len(pos) == 0,
    }


def run_verifier() -> dict[str, Any]:
    """Independent consistency checks after commits / on demand."""
    found: list[dict[str, Any]] = []
    inv = {i["id"]: i for i in get_inventory()}
    pos = query_for_store("purchase_orders")
    invoices = query_for_store("invoices")
    payables = query_for_store("payables")
    today = date.today().isoformat()

    for po in pos:
        if po.get("status") == "sent":
            # late delivery heuristic: sent and planted older scenario without GRN
            if not po.get("grn_id") and po.get("planted_scenario"):
                found.append(
                    create_exception(
                        type="PO_UNCONFIRMED",
                        severity="attention_needed",
                        explanation=f"PO {po['id']} sent but goods not confirmed yet.",
                        recommended_action="Open Receiving and confirm delivery or follow up on WhatsApp.",
                        entity_refs={"po_id": po["id"]},
                        agent="verifier",
                    )
                )

    for inv_doc in invoices:
        if inv_doc.get("status") in ("posted", "matched") and not inv_doc.get("payable_id"):
            # approved invoice without payable
            found.append(
                create_exception(
                    type="OVERDUE_PAYABLE",
                    severity="action_required",
                    explanation=f"Invoice {inv_doc['id']} approved/matched but no payable linked.",
                    recommended_action="Post payable from invoice review.",
                    entity_refs={"invoice_id": inv_doc["id"]},
                    agent="verifier",
                )
            )

    for pay in payables:
        if pay.get("status") == "open" and pay.get("due_date", "") < today:
            found.append(
                create_exception(
                    type="OVERDUE_PAYABLE",
                    severity="action_required",
                    explanation=f"Payable {pay['id']} overdue (due {pay.get('due_date')}).",
                    recommended_action="Schedule payment or record payment after approval.",
                    entity_refs={"payable_id": pay["id"], "supplier_id": pay.get("supplier_id")},
                    agent="verifier",
                )
            )

    for item in inv.values():
        if item.get("status") == "stockout_risk":
            found.append(
                create_exception(
                    type="STOCKOUT_RISK",
                    severity="action_required",
                    explanation=(
                        f"{item.get('name')} has ~{item.get('days_of_cover')} days of cover "
                        f"({item.get('stock_qty')} units)."
                    ),
                    recommended_action="Run replenishment draft and approve PO.",
                    entity_refs={"product_id": item["id"]},
                    agent="verifier",
                )
            )
        exp = item.get("expiry_soonest")
        if exp and exp <= today:
            found.append(
                create_exception(
                    type="EXPIRY_RISK",
                    severity="attention_needed",
                    explanation=f"{item.get('name')} has batch expiry {exp}.",
                    recommended_action="Markdown or prioritize sale of soon-to-expire batch.",
                    entity_refs={"product_id": item["id"]},
                    agent="verifier",
                )
            )

    # Injected inconsistency check: stock vs sum of batches already in get_inventory;
    # additionally flag invoice with exceptions still open
    for inv_doc in invoices:
        if inv_doc.get("status") == "needs_review":
            types = [e.get("type") for e in (inv_doc.get("match_result") or {}).get("exceptions", [])]
            found.append(
                create_exception(
                    type="LOW_CONFIDENCE_EXTRACTION" if "LOW_CONFIDENCE_EXTRACTION" in types else "PRICE_MISMATCH",
                    severity="action_required",
                    explanation=f"Invoice {inv_doc['id']} waiting for human review ({', '.join(types) or 'exceptions'}).",
                    recommended_action="Open invoice review, correct fields, approve receipt.",
                    entity_refs={"invoice_id": inv_doc["id"], "po_id": inv_doc.get("po_id")},
                    agent="verifier",
                )
            )

    log_agent_run(
        agent="verifier",
        action="run_verifier",
        inputs={},
        outputs={"exceptions_created": len(found)},
        reason="Independent consistency sweep",
    )
    return {"created": found, "count": len(found), "is_demo": True}
