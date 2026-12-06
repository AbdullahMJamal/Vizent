"""Goods receipt, invoice exceptions, stock commits."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

from app.core.audit import already_done, log_agent_run, make_idempotency_key, mark_done
from app.core.db import get_doc, query_for_store, set_doc, utcnow
from app.core.store_ctx import belongs_to_store, with_store_fields
from app.tools.matching import match_invoice_to_po
from app.tools.payables import post_invoice_payable


def _exception_key(ex_type: str | None, entity_refs: dict[str, Any] | None) -> str:
    refs = entity_refs or {}
    parts = [
        str(ex_type or "UNK"),
        str(refs.get("invoice_id") or ""),
        str(refs.get("po_id") or ""),
        str(refs.get("payable_id") or ""),
        str(refs.get("product_id") or ""),
        str(refs.get("supplier_id") or ""),
    ]
    raw = "|".join(parts)
    return "ex_" + make_idempotency_key(raw)[:20]


def create_exception(**fields: Any) -> dict[str, Any]:
    """Idempotent: same type+entity refs reuse one open exception instead of flooding Control Tower."""
    refs = fields.get("entity_refs") or {}
    ex_id = _exception_key(fields.get("type"), refs)
    existing = get_doc("exceptions", ex_id)
    if existing and existing.get("status") == "open":
        return {"id": ex_id, **existing, "deduped": True}

    doc = with_store_fields(
        {
            "type": fields.get("type"),
            "severity": fields.get("severity", "attention_needed"),
            "status": fields.get("status", "open"),
            "entity_refs": refs,
            "explanation": fields.get("explanation", ""),
            "recommended_action": fields.get("recommended_action", ""),
            "detected_at": utcnow().isoformat(),
            "resolved_at": None,
        }
    )
    set_doc("exceptions", ex_id, doc, merge=True)
    log_agent_run(
        agent=fields.get("agent", "verifier"),
        action="create_exception",
        inputs=fields,
        outputs={"exception_id": ex_id},
        reason=doc["explanation"],
    )
    return {"id": ex_id, **doc}


def list_exceptions(status: str | None = "open") -> list[dict[str, Any]]:
    rows = query_for_store("exceptions")
    if status:
        rows = [r for r in rows if r.get("status") == status]
    # Collapse legacy duplicate UUID exceptions (same type + entity)
    collapsed: dict[str, dict[str, Any]] = {}
    for r in rows:
        key = _exception_key(r.get("type"), r.get("entity_refs") or {})
        prev = collapsed.get(key)
        if not prev or str(r.get("detected_at") or "") > str(prev.get("detected_at") or ""):
            collapsed[key] = r
    rows = list(collapsed.values())
    severity_rank = {
        "action_required": 0,
        "attention_needed": 1,
        "waiting_for_approval": 2,
        "processing": 3,
        "failed": 0,
        "healthy": 9,
    }
    rows.sort(key=lambda r: (severity_rank.get(r.get("severity", ""), 5), r.get("detected_at", "")))
    return rows


def confirm_goods_receipt(
    *,
    po_id: str,
    lines: list[dict[str, Any]],
    decided_by: str = "receiver",
) -> dict[str, Any]:
    key = make_idempotency_key("grn", po_id, str(sorted((l.get("product_id"), l.get("qty")) for l in lines)))
    cached = already_done(key)
    if cached:
        return cached["result"]

    po = get_doc("purchase_orders", po_id)
    if not po or not belongs_to_store(po):
        raise ValueError("PO not found")

    grn_id = f"GRN-{uuid.uuid4().hex[:8].upper()}"
    batches = []
    for line in lines:
        pid = line["product_id"]
        qty = float(line["qty"])
        if qty <= 0:
            raise ValueError("Quantity must be > 0")
        prod = get_doc("products", pid)
        shelf = int((prod or {}).get("shelf_life_days", 180) or 180)
        expiry = (date.today() + timedelta(days=shelf)).isoformat()
        batch_id = f"BATCH-{uuid.uuid4().hex[:8].upper()}"
        batch = with_store_fields(
            {
                "product_id": pid,
                "qty": qty,
                "expiry_date": expiry,
                "received_at": utcnow().isoformat(),
                "po_id": po_id,
                "grn_id": grn_id,
            }
        )
        set_doc("stock_batches", batch_id, batch, merge=False)
        batches.append({"id": batch_id, **batch})

    set_doc(
        "goods_receipts",
        grn_id,
        with_store_fields(
            {
                "po_id": po_id,
                "lines": lines,
                "received_by": decided_by,
                "received_at": utcnow().isoformat(),
                "batch_ids": [b["id"] for b in batches],
            }
        ),
        merge=False,
    )
    set_doc("purchase_orders", po_id, {"status": "received", "grn_id": grn_id})
    result = {"grn_id": grn_id, "batches": batches, "po_id": po_id}
    mark_done(key, result)
    log_agent_run(
        agent="receiving",
        action="confirm_goods_receipt",
        inputs={"po_id": po_id, "lines": lines},
        outputs={"grn_id": grn_id, "batches": len(batches)},
        reason="Stock batches created after human confirmation",
        actor=decided_by,
    )
    return result


def process_extracted_invoice(
    *,
    invoice_id: str,
    extracted: dict[str, Any],
    po_id: str,
) -> dict[str, Any]:
    """Match extracted invoice (from vision or planted demo) to PO; raise exceptions."""
    po = get_doc("purchase_orders", po_id)
    if not po or not belongs_to_store(po):
        raise ValueError("PO not found")

    # Duplicate check
    existing = [
        i
        for i in query_for_store("invoices")
        if i.get("extracted_json", {}).get("invoice_number") == extracted.get("invoice_number")
        and i.get("id") != invoice_id
        and i.get("status") != "rejected"
    ]
    supplier_items = [
        si for si in query_for_store("supplier_items") if si.get("supplier_id") == po["supplier_id"]
    ]
    match = match_invoice_to_po(extracted=extracted, po=po, supplier_items=supplier_items)
    # Persist name/SKU → product_id resolution so claim/approve use real IDs
    resolved = match.get("resolved_lines") or match.get("matched_lines") or extracted.get("lines") or []
    extracted = {
        **extracted,
        "lines": [
            {
                "product_id": l.get("product_id"),
                "sku": l.get("sku"),
                "name": l.get("name"),
                "qty": l.get("qty"),
                "unit_price": l.get("unit_price"),
                "line_total": l.get("line_total"),
                "confidence": l.get("confidence", 0.9),
            }
            for l in resolved
        ],
    }
    if existing:
        match["exceptions"].append(
            {
                "type": "DUPLICATE_INVOICE",
                "severity": "action_required",
                "product_id": None,
                "explanation": f"Invoice {extracted.get('invoice_number')} already processed.",
                "recommended_action": "Reject duplicate upload.",
            }
        )
        match["status"] = "exceptions"

    ex_ids = []
    for ex in match["exceptions"]:
        created = create_exception(
            type=ex["type"],
            severity=ex["severity"],
            explanation=ex["explanation"],
            recommended_action=ex["recommended_action"],
            entity_refs={"invoice_id": invoice_id, "po_id": po_id, "product_id": ex.get("product_id")},
            agent="invoice",
        )
        ex_ids.append(created["id"])

    set_doc(
        "invoices",
        invoice_id,
        with_store_fields(
            {
                "extracted_json": extracted,
                "match_result": match,
                "exception_ids": ex_ids,
                "po_id": po_id,
                "status": "needs_review" if match["exceptions"] else "matched",
            }
        ),
    )
    log_agent_run(
        agent="invoice",
        action="match_invoice_to_po",
        inputs={"invoice_id": invoice_id, "po_id": po_id},
        outputs={"exceptions": [e["type"] for e in match["exceptions"]]},
        reason="Deterministic match after extraction",
    )
    return {"invoice_id": invoice_id, "match": match, "exception_ids": ex_ids}


def approve_invoice_and_receive(
    *,
    invoice_id: str,
    corrected_lines: list[dict[str, Any]] | None = None,
    decided_by: str = "manager",
) -> dict[str, Any]:
    key = make_idempotency_key("approve_invoice", invoice_id)
    cached = already_done(key)
    if cached:
        return cached["result"]

    inv = get_doc("invoices", invoice_id)
    if not inv:
        raise ValueError("Invoice not found")
    po_id = inv.get("po_id")
    extracted = inv.get("extracted_json") or {}
    lines = corrected_lines or [
        {
            "product_id": l.get("product_id"),
            "qty": float(l.get("qty") or 0),
            "name": l.get("name"),
            "sku": l.get("sku"),
        }
        for l in extracted.get("lines", [])
        if l.get("product_id")
    ]
    if not lines:
        raise ValueError(
            "No matched product lines to receive — run match after linking a PO, or load lines from the PO"
        )
    grn = confirm_goods_receipt(po_id=po_id, lines=lines, decided_by=decided_by)
    amount = float(extracted.get("grand_total") or sum(float(l.get("line_total", 0)) for l in extracted.get("lines", [])))
    payable = post_invoice_payable(
        invoice_id=invoice_id,
        supplier_id=get_doc("purchase_orders", po_id)["supplier_id"],
        amount=amount,
        decided_by=decided_by,
    )
    # resolve exceptions
    for ex_id in inv.get("exception_ids", []):
        set_doc("exceptions", ex_id, {"status": "resolved", "resolved_at": utcnow().isoformat()})

    # Book Value Ledger from match exceptions (idempotent via invoice-scoped keys in record helper)
    try:
        from app.tools.value_ledger import record_ledger_entry
        from app.core.db import get_doc as _get

        match = inv.get("match_result") or {}
        existing_claim = _get("claims", "CLM-DEMO-PLANTED" if invoice_id == "INV-DEMO-PLANTED" else f"CLM-{invoice_id[-8:].upper()}")
        claim_lines = (existing_claim or {}).get("lines") or []
        if not claim_lines and match.get("exceptions"):
            # lightweight amount estimate from exceptions without creating claim
            po = get_doc("purchase_orders", po_id) or {}
            po_by = {l.get("product_id"): l for l in (po.get("lines") or [])}
            extracted = inv.get("extracted_json") or {}
            for ex in match.get("exceptions") or []:
                et = ex.get("type")
                pid = ex.get("product_id")
                inv_line = next((l for l in (extracted.get("lines") or []) if l.get("product_id") == pid), None)
                po_line = po_by.get(pid)
                amount = 0.0
                if et in ("PRICE_MISMATCH", "PRICE_INCREASE") and inv_line and po_line:
                    amount = max(0, float(inv_line.get("unit_price") or 0) - float(po_line.get("unit_price") or 0)) * float(
                        inv_line.get("qty") or 0
                    )
                elif et == "SHORT_DELIVERY" and inv_line and po_line:
                    amount = max(0, float(po_line.get("qty") or 0) - float(inv_line.get("qty") or 0)) * float(
                        po_line.get("unit_price") or 0
                    )
                elif et == "ARITHMETIC_ERROR" and inv_line:
                    expected = float(inv_line.get("qty") or 0) * float(inv_line.get("unit_price") or 0)
                    amount = max(0, float(inv_line.get("line_total") or 0) - expected)
                if amount > 0:
                    claim_lines.append({"type": et, "amount": round(amount, 2), "reason": ex.get("explanation")})
        seen_overcharge_products: set[str] = set()
        for line in claim_lines:
            et = str(line.get("type") or "")
            pid = str(line.get("product_id") or "")
            # Avoid double-booking PRICE_MISMATCH + PRICE_INCREASE on the same line
            if et in ("PRICE_MISMATCH", "PRICE_INCREASE"):
                if pid and pid in seen_overcharge_products:
                    continue
                if pid:
                    seen_overcharge_products.add(pid)
            kind = {
                "PRICE_MISMATCH": "overcharge_caught",
                "PRICE_INCREASE": "overcharge_caught",
                "SHORT_DELIVERY": "shortage_caught",
                "ARITHMETIC_ERROR": "arithmetic_caught",
            }.get(et, "exception_caught")
            record_ledger_entry(
                kind=kind,
                amount_pkr=float(line.get("amount") or 0),
                source_refs={"invoice_id": invoice_id, "po_id": po_id},
                explanation=str(line.get("reason") or kind),
            )
    except Exception:  # noqa: BLE001
        pass

    result = {"invoice_id": invoice_id, "grn": grn, "payable": payable}
    mark_done(key, result)
    log_agent_run(
        agent="invoice",
        action="approve_invoice",
        inputs={"invoice_id": invoice_id},
        outputs={"grn_id": grn["grn_id"], "payable_id": payable["payable_id"]},
        reason="Manager approved corrected receipt; stock + payable committed",
        actor=decided_by,
    )
    return result
