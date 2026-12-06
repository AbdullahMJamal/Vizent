"""Supplier claims / credit notes — drafted from invoice match exceptions."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any
from urllib.parse import quote

from app.core.audit import log_agent_run, make_idempotency_key, already_done, mark_done
from app.core.db import get_doc, query_for_store, set_doc, utcnow
from app.core.store_ctx import belongs_to_store, with_store_fields


def list_claims(status: str | None = None) -> list[dict[str, Any]]:
    rows = query_for_store("claims")
    if status:
        rows = [r for r in rows if r.get("status") == status]
    rows.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return rows


def draft_claim_from_invoice(invoice_id: str) -> dict[str, Any]:
    inv = get_doc("invoices", invoice_id)
    if not inv or not belongs_to_store(inv):
        raise ValueError("Invoice not found")
    match = inv.get("match_result") or {}
    exceptions = match.get("exceptions") or []
    if not exceptions:
        raise ValueError("No match exceptions — run invoice match first")

    po = get_doc("purchase_orders", inv.get("po_id") or "") or {}
    if not po or not belongs_to_store(po):
        raise ValueError("Invoice has no linked purchase order for this store")
    supplier_id = po.get("supplier_id")
    if not supplier_id:
        raise ValueError("Linked PO has no supplier — fix the order before drafting a claim")
    supplier = get_doc("suppliers", supplier_id) or {}
    if supplier and not belongs_to_store(supplier):
        supplier = {}
    extracted = inv.get("extracted_json") or {}
    lines = extracted.get("lines") or []
    po_lines = {l.get("product_id"): l for l in (po.get("lines") or [])}

    claim_lines: list[dict[str, Any]] = []
    total = 0.0
    seen_price_products: set[str] = set()
    for ex in exceptions:
        et = ex.get("type")
        pid = ex.get("product_id")
        inv_line = next((l for l in lines if l.get("product_id") == pid), None)
        po_line = po_lines.get(pid) if pid else None
        amount = 0.0
        reason = ex.get("explanation") or et
        if et in ("PRICE_MISMATCH", "PRICE_INCREASE") and inv_line and po_line:
            if pid and pid in seen_price_products:
                continue
            if pid:
                seen_price_products.add(str(pid))
            delta = float(inv_line.get("unit_price") or 0) - float(po_line.get("unit_price") or 0)
            qty = float(inv_line.get("qty") or po_line.get("qty") or 0)
            amount = round(max(0, delta) * qty, 2)
            reason = f"Overcharge {delta:.0f}/unit × {qty:g} on {inv_line.get('name')}"
        elif et == "SHORT_DELIVERY" and inv_line and po_line:
            short = float(po_line.get("qty") or 0) - float(inv_line.get("qty") or 0)
            price = float(po_line.get("unit_price") or inv_line.get("unit_price") or 0)
            amount = round(max(0, short) * price, 2)
            reason = f"Short {short:g} × Rs {price:g} on {inv_line.get('name')}"
        elif et == "ARITHMETIC_ERROR" and inv_line:
            expected = float(inv_line.get("qty") or 0) * float(inv_line.get("unit_price") or 0)
            claimed = float(inv_line.get("line_total") or 0)
            amount = round(max(0, claimed - expected), 2)
            reason = f"Line total overstated by Rs {amount:g} on {inv_line.get('name')}"
        if amount <= 0:
            continue
        claim_lines.append(
            {
                "type": et,
                "product_id": pid,
                "amount": amount,
                "reason": reason,
            }
        )
        total += amount

    if total <= 0:
        raise ValueError("Could not compute a claimable amount from exceptions")

    claim_id = f"CLM-{invoice_id[-8:].upper()}-{uuid.uuid4().hex[:4].upper()}"
    # Stable demo claim id for planted invoice
    if invoice_id == "INV-DEMO-PLANTED":
        claim_id = "CLM-DEMO-PLANTED"

    doc = with_store_fields(
        {
            "invoice_id": invoice_id,
            "po_id": inv.get("po_id"),
            "supplier_id": supplier_id,
            "supplier_name": supplier.get("name") or extracted.get("supplier"),
            "status": "draft",
            "lines": claim_lines,
            "amount": round(total, 2),
            "currency": "PKR",
            "created_by_agent": "supplier",
            "created_at": utcnow().isoformat(),
        }
    )
    set_doc("claims", claim_id, doc, merge=True)
    log_agent_run(
        agent="supplier",
        action="draft_claim",
        inputs={"invoice_id": invoice_id},
        outputs={"claim_id": claim_id, "amount": total},
        reason="Drafted supplier claim from invoice match exceptions",
    )
    return {"id": claim_id, **doc}


def draft_claim_whatsapp(claim_id: str, lang: str = "en") -> dict[str, Any]:
    claim = get_doc("claims", claim_id)
    if not claim:
        raise ValueError("Claim not found")
    supplier = get_doc("suppliers", claim.get("supplier_id") or "") or {}
    name = claim.get("supplier_name") or supplier.get("name") or "Supplier"
    if lang == "ur":
        parts = [f"السلام علیکم {name}،", f"کلیم {claim_id} — رقم Rs {claim.get('amount')}:"]
        for l in claim.get("lines") or []:
            parts.append(f"- {l.get('reason')}")
        parts.append("براہ کرم کریڈٹ نوٹ بھیجیں۔ — VIZENT")
    else:
        parts = [
            f"Assalam o Alaikum {name},",
            f"Claim {claim_id} for Rs {claim.get('amount')}:",
        ]
        for l in claim.get("lines") or []:
            parts.append(f"- {l.get('reason')}")
        parts.append("Please issue a credit note. — VIZENT")
    text = "\n".join(parts)
    phone = "".join(c for c in str(supplier.get("whatsapp") or supplier.get("phone") or "") if c.isdigit())
    wa = f"https://wa.me/{phone}?text={quote(text)}" if phone else None
    return {"claim_id": claim_id, "message": text, "wa_me_link": wa, "phone": phone or None}


def approve_claim(claim_id: str, decided_by: str = "manager") -> dict[str, Any]:
    key = make_idempotency_key("approve_claim", claim_id)
    cached = already_done(key)
    if cached:
        return cached["result"]

    claim = get_doc("claims", claim_id)
    if not claim:
        raise ValueError("Claim not found")
    if claim.get("status") not in ("draft", "pending_approval"):
        raise ValueError(f"Claim not approvable (status={claim.get('status')})")

    credit_id = f"CN-{claim_id[-8:]}"
    set_doc(
        "claims",
        claim_id,
        {
            "status": "approved",
            "approved_by": decided_by,
            "approved_at": utcnow().isoformat(),
            "credit_note_id": credit_id,
        },
        merge=True,
    )
    # Record credit note as a zeroed payable adjustment marker
    set_doc(
        "payables",
        f"CN-{claim_id}",
        with_store_fields(
            {
                "supplier_id": claim.get("supplier_id"),
                "invoice_id": claim.get("invoice_id"),
                "claim_id": claim_id,
                "amount": -float(claim.get("amount") or 0),
                "due_date": date.today().isoformat(),
                "status": "credit_note",
                "currency": "PKR",
            }
        ),
        merge=False,
    )

    # Value Ledger is booked once on invoice approve (exception math). Claim approve creates the credit note only.

    result = {"claim_id": claim_id, "status": "approved", "credit_note_id": credit_id, "amount": claim.get("amount")}
    mark_done(key, result)
    log_agent_run(
        agent="supplier",
        action="approve_claim",
        inputs={"claim_id": claim_id},
        outputs=result,
        reason="Manager approved supplier claim / credit note",
        actor=decided_by,
    )
    return result
