"""Payables and payments."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from app.core.audit import already_done, log_agent_run, make_idempotency_key, mark_done
from app.core.db import get_doc, query_for_store, set_doc, utcnow
from app.core.store_ctx import belongs_to_store, with_store_fields


def list_payables(status: str | None = None) -> list[dict[str, Any]]:
    rows = query_for_store("payables")
    if status:
        rows = [r for r in rows if r.get("status") == status]
    today = date.today().isoformat()
    for r in rows:
        due = r.get("due_date", "")
        r["overdue"] = r.get("status") == "open" and due < today
    rows.sort(key=lambda r: r.get("due_date", ""))
    return rows


def weekly_payment_plan() -> list[dict[str, Any]]:
    open_rows = [r for r in list_payables() if r.get("status") == "open"]
    open_rows.sort(key=lambda r: (r.get("due_date", ""), -float(r.get("amount", 0))))
    log_agent_run(
        agent="supplier",
        action="weekly_payment_plan",
        inputs={},
        outputs={"count": len(open_rows)},
        reason="Sorted open payables by due date",
    )
    return open_rows


def post_invoice_payable(
    *,
    invoice_id: str,
    supplier_id: str,
    amount: float,
    decided_by: str = "manager",
) -> dict[str, Any]:
    key = make_idempotency_key("post_payable", invoice_id)
    cached = already_done(key)
    if cached:
        return cached["result"]

    supplier = get_doc("suppliers", supplier_id)
    if not supplier:
        raise ValueError("Unknown supplier")
    terms = int(supplier.get("payment_terms_days", 14))
    due = (date.today() + timedelta(days=terms)).isoformat()
    pay_id = f"PAY-{invoice_id[-8:].upper()}"
    doc = with_store_fields(
        {
            "supplier_id": supplier_id,
            "invoice_id": invoice_id,
            "amount": amount,
            "due_date": due,
            "status": "open",
            "currency": "PKR",
            "created_at": utcnow().isoformat(),
        }
    )
    set_doc("payables", pay_id, doc, merge=False)
    set_doc("invoices", invoice_id, {"status": "posted", "payable_id": pay_id})
    result = {"payable_id": pay_id, **doc}
    mark_done(key, result)
    log_agent_run(
        agent="supplier",
        action="post_invoice",
        inputs={"invoice_id": invoice_id, "amount": amount},
        outputs=result,
        reason=f"Payable due in {terms} days",
        actor=decided_by,
    )
    return result


def record_payment(payable_id: str, amount: float | None = None, decided_by: str = "owner") -> dict[str, Any]:
    key = make_idempotency_key("record_payment", payable_id)
    cached = already_done(key)
    if cached:
        return cached["result"]

    pay = get_doc("payables", payable_id)
    if not pay or not belongs_to_store(pay):
        raise ValueError("Payable not found")
    if pay.get("status") == "paid":
        return {"payable_id": payable_id, "status": "paid", "idempotent": True}

    amt = float(amount if amount is not None else pay.get("amount", 0))
    payment_id = str(uuid.uuid4())
    set_doc(
        "payments",
        payment_id,
        with_store_fields(
            {
                "payable_id": payable_id,
                "supplier_id": pay["supplier_id"],
                "amount": amt,
                "paid_at": utcnow().isoformat(),
                "decided_by": decided_by,
            }
        ),
        merge=False,
    )
    set_doc("payables", payable_id, {"status": "paid", "paid_at": utcnow().isoformat(), "payment_id": payment_id})
    result = {"payable_id": payable_id, "payment_id": payment_id, "status": "paid", "amount": amt}
    mark_done(key, result)
    log_agent_run(
        agent="supplier",
        action="record_payment",
        inputs={"payable_id": payable_id},
        outputs=result,
        reason="Human approved payment",
        actor=decided_by,
    )
    return result
