"""PO draft/approve and supplier message tools."""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import quote

from app.core.audit import already_done, log_agent_run, make_idempotency_key, mark_done
from app.core.db import get_doc, query_for_store, set_doc, utcnow
from app.core.store_ctx import belongs_to_store, current_workspace, with_store_fields
from app.tools.forecast import suggested_order_qty
from app.tools.inventory import get_inventory


def list_suppliers() -> list[dict[str, Any]]:
    rows = query_for_store("suppliers")
    log_agent_run(agent="tool", action="list_suppliers", inputs={}, outputs={"count": len(rows)})
    return rows


def list_purchase_orders(status: str | None = None) -> list[dict[str, Any]]:
    rows = query_for_store("purchase_orders")
    if status:
        rows = [r for r in rows if r.get("status") == status]
    rows.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    return rows


def _slug_token(raw: str, *, fallback: str = "X") -> str:
    cleaned = "".join(c for c in (raw or "").upper() if c.isalnum())
    return (cleaned[:8] or fallback)


def create_supplier(
    *,
    name: str,
    whatsapp: str | None = None,
    phone: str | None = None,
    city: str | None = None,
    lead_time_days: int = 2,
    payment_terms_days: int = 14,
    reliability_score: float = 0.8,
) -> dict[str, Any]:
    name = (name or "").strip()
    if not name:
        raise ValueError("Supplier name is required")
    lead = max(0, int(lead_time_days or 2))
    terms = max(0, int(payment_terms_days or 14))
    rel = min(1.0, max(0.0, float(reliability_score if reliability_score is not None else 0.8)))
    wa = _digits_phone(whatsapp) or None
    ph = _digits_phone(phone) or wa
    sid = f"SUP-{_slug_token(name)}-{uuid.uuid4().hex[:6].upper()}"
    doc = with_store_fields(
        {
            "name": name,
            "whatsapp": wa,
            "phone": ph,
            "city": (city or "").strip() or None,
            "lead_time_days": lead,
            "payment_terms_days": terms,
            "reliability_score": rel,
            "created_at": utcnow().isoformat(),
            "created_by_agent": "manual",
        }
    )
    set_doc("suppliers", sid, doc, merge=False)
    out = {"id": sid, **doc}
    log_agent_run(
        agent="supplier",
        action="create_supplier",
        inputs={"name": name},
        outputs={"supplier_id": sid},
        reason="Manager added a supplier",
        actor="manager",
    )
    return out


def create_manual_purchase_order(
    *,
    supplier_id: str,
    lines: list[dict[str, Any]],
) -> dict[str, Any]:
    """Create a draft PO; each line upserts a lightweight product + supplier_item."""
    supplier = get_doc("suppliers", supplier_id)
    if not supplier or not belongs_to_store(supplier):
        raise ValueError("Supplier not found")
    if not lines:
        raise ValueError("Order must have at least one line")

    cleaned: list[dict[str, Any]] = []
    for raw in lines:
        name = str(raw.get("name") or "").strip()
        qty = float(raw.get("qty") or 0)
        price = float(raw.get("unit_price") or 0)
        if not name:
            raise ValueError("Each line needs a product name")
        if qty <= 0:
            raise ValueError(f"Invalid qty for {name}")
        if price < 0:
            raise ValueError(f"Invalid unit_price for {name}")

        sku = str(raw.get("sku") or "").strip().upper() or f"SKU-{_slug_token(name)}-{uuid.uuid4().hex[:4].upper()}"
        product_id = str(raw.get("product_id") or "").strip() or f"PRD-{uuid.uuid4().hex[:8].upper()}"
        existing = get_doc("products", product_id) if raw.get("product_id") else None
        if not existing or not belongs_to_store(existing):
            product = with_store_fields(
                {
                    "sku": sku,
                    "name": name,
                    "name_ur": raw.get("name_ur") or name,
                    "category": raw.get("category") or "General",
                    "unit": raw.get("unit") or "pcs",
                    "pack_size": int(raw.get("pack_size") or 1),
                    "shelf_life_days": int(raw.get("shelf_life_days") or 365),
                    "reorder_point": int(raw.get("reorder_point") or max(1, int(qty))),
                    "par_level": int(raw.get("par_level") or max(2, int(qty) * 2)),
                    "list_price": price,
                    "created_at": utcnow().isoformat(),
                    "created_by_agent": "manual",
                }
            )
            set_doc("products", product_id, product, merge=False)
        else:
            product_id = existing["id"]
            sku = existing.get("sku") or sku
            name = existing.get("name") or name

        si_id = f"SI-{supplier_id[-6:]}-{product_id[-6:]}-{uuid.uuid4().hex[:4].upper()}"
        set_doc(
            "supplier_items",
            si_id,
            with_store_fields(
                {
                    "supplier_id": supplier_id,
                    "product_id": product_id,
                    "agreed_price": price,
                    "currency": "PKR",
                    "created_at": utcnow().isoformat(),
                }
            ),
            merge=False,
        )
        cleaned.append(
            {
                "product_id": product_id,
                "sku": sku,
                "name": name,
                "qty": qty,
                "unit_price": price,
                "line_total": round(qty * price, 2),
            }
        )

    po_id = f"PO-MANUAL-{_slug_token(supplier.get('name') or supplier_id)}-{uuid.uuid4().hex[:6].upper()}"
    totals = round(sum(l["line_total"] for l in cleaned), 2)
    doc = with_store_fields(
        {
            "supplier_id": supplier_id,
            "supplier_name": supplier.get("name"),
            "status": "draft",
            "lines": cleaned,
            "totals": totals,
            "currency": "PKR",
            "created_by_agent": "manual",
            "approved_by": None,
            "reasoning": [f"Manual draft for {supplier.get('name')} — review qty & WhatsApp before send."],
            "created_at": utcnow().isoformat(),
        }
    )
    set_doc("purchase_orders", po_id, doc, merge=False)
    out = {"id": po_id, **doc}
    log_agent_run(
        agent="supplier",
        action="create_manual_purchase_order",
        inputs={"supplier_id": supplier_id, "lines": len(cleaned)},
        outputs={"po_id": po_id, "totals": totals},
        reason="Manager created a manual draft PO",
        actor="manager",
    )
    return out


_EMPTY_HINTS = {
    "no_products": "No catalog yet — add a supplier and create an order below.",
    "no_suppliers": "Add a supplier first, then create an order (or draft replenishment after stock exists).",
    "no_low_stock": "Nothing is low on stock right now — create a manual order if you still need to buy.",
    "no_supplier_link": "Low-stock items have no supplier prices linked — add a supplier and create an order with those products.",
}


def diagnose_replenishment_empty() -> dict[str, Any]:
    products = query_for_store("products", limit=5)
    suppliers = query_for_store("suppliers", limit=5)
    if not products:
        reason = "no_products"
    elif not suppliers:
        reason = "no_suppliers"
    else:
        low = get_inventory(low_stock_only=True)
        if not low:
            reason = "no_low_stock"
        else:
            items = query_for_store("supplier_items", limit=2000)
            linked = {si.get("product_id") for si in items}
            if not any(row.get("id") in linked for row in low):
                reason = "no_supplier_link"
            else:
                reason = "no_low_stock"
    return {"empty_reason": reason, "hint": _EMPTY_HINTS[reason]}


def draft_purchase_orders_for_low_stock() -> dict[str, Any]:
    """Replenishment: group low-stock items by best supplier, create draft POs."""
    products = query_for_store("products", limit=1)
    suppliers_list = query_for_store("suppliers")
    suppliers = {s["id"]: s for s in suppliers_list}
    if not products:
        meta = diagnose_replenishment_empty()
        return {"drafts": [], **meta}
    if not suppliers:
        meta = diagnose_replenishment_empty()
        return {"drafts": [], **meta}

    low = get_inventory(low_stock_only=True)
    items = query_for_store("supplier_items", limit=2000)

    # best supplier per product: lowest agreed_price with decent reliability
    best: dict[str, dict[str, Any]] = {}
    for si in items:
        pid = si["product_id"]
        sid = si["supplier_id"]
        sup = suppliers.get(sid)
        if not sup:
            continue
        score = float(si.get("agreed_price", 9999)) - float(sup.get("reliability_score", 0.5))
        prev = best.get(pid)
        if not prev or score < prev["_score"]:
            best[pid] = {**si, "_score": score, "supplier": sup}

    by_supplier: dict[str, list] = {}
    reasons: dict[str, list] = {}
    for row in low:
        pid = row["id"]
        choice = best.get(pid)
        if not choice:
            continue
        sid = choice["supplier_id"]
        lead = int(choice["supplier"].get("lead_time_days", 2))
        pack = int(row.get("pack_size", 1) or 1)
        qty = suggested_order_qty(
            stock_qty=float(row["stock_qty"]),
            forecast_daily=float(row["forecast_daily"]),
            lead_time_days=lead,
            cover_days=7,
            pack_size=pack,
        )
        if qty <= 0:
            qty = pack * 2
        reason = (
            f"{row.get('name')}: {row['stock_qty']} left, sells ~{row['forecast_daily']}/day, "
            f"lead {lead}d. Order {qty} to cover 7 days after delivery. "
            f"Chose {choice['supplier']['name']} at Rs {choice['agreed_price']}."
        )
        by_supplier.setdefault(sid, []).append(
            {
                "product_id": pid,
                "sku": row.get("sku"),
                "name": row.get("name"),
                "qty": qty,
                "unit_price": float(choice["agreed_price"]),
                "line_total": round(qty * float(choice["agreed_price"]), 2),
            }
        )
        reasons.setdefault(sid, []).append(reason)

    drafts = []
    for sid, lines in by_supplier.items():
        po_id = f"PO-DRAFT-{sid[-4:].upper()}-{uuid.uuid4().hex[:6].upper()}"
        totals = round(sum(l["line_total"] for l in lines), 2)
        doc = {
            "supplier_id": sid,
            "supplier_name": suppliers[sid]["name"],
            "status": "draft",
            "lines": lines,
            "totals": totals,
            "currency": "PKR",
            "created_by_agent": "replenishment",
            "approved_by": None,
            "reasoning": reasons[sid],
            "created_at": utcnow().isoformat(),
        }
        doc = with_store_fields(doc)
        set_doc("purchase_orders", po_id, doc, merge=False)
        drafts.append({"id": po_id, **doc})

    log_agent_run(
        agent="replenishment",
        action="draft_purchase_order",
        inputs={"low_stock_count": len(low)},
        outputs={"drafts": [d["id"] for d in drafts]},
        reason="Auto-drafted POs for stockout risk items",
    )
    if drafts:
        return {"drafts": drafts, "empty_reason": None, "hint": None}
    meta = diagnose_replenishment_empty()
    return {"drafts": [], **meta}


def _digits_phone(raw: str | None) -> str:
    return "".join(c for c in str(raw or "") if c.isdigit())


def draft_supplier_contact(
    supplier_id: str,
    *,
    lang: str = "en",
    phone: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """Greeting WhatsApp draft for a supplier (no PO required)."""
    supplier = get_doc("suppliers", supplier_id)
    if not supplier or not belongs_to_store(supplier):
        raise ValueError("Supplier not found")
    name = supplier.get("name") or "supplier"
    if message and message.strip():
        text = message.strip()
    elif lang == "ur":
        text = f"السلام علیکم {name}،\nہم آرڈر بھیجنا چاہتے ہیں۔ براہ کرم تصدیق کریں۔ — VIZENT"
    else:
        text = f"Assalam o Alaikum {name},\nWe'd like to place an order. Please confirm availability. — VIZENT"
    default_phone = supplier.get("whatsapp") or supplier.get("phone") or ""
    phone_digits = _digits_phone(phone) or _digits_phone(default_phone)
    wa = f"https://wa.me/{phone_digits}?text={quote(text)}" if phone_digits else None
    result = {
        "supplier_id": supplier_id,
        "supplier_name": name,
        "message": text,
        "wa_me_link": wa,
        "lang": lang,
        "phone": phone_digits or None,
        "is_demo": current_workspace() == "demo",
    }
    log_agent_run(
        agent="supplier",
        action="draft_supplier_contact",
        inputs={"supplier_id": supplier_id, "lang": lang},
        outputs={"has_link": bool(wa)},
        reason="WhatsApp greeting for supplier (human must tap send)",
    )
    return result


def draft_supplier_message(
    po_id: str,
    lang: str = "en",
    *,
    phone: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    po = get_doc("purchase_orders", po_id)
    if not po or not belongs_to_store(po):
        raise ValueError(f"PO not found: {po_id}")
    supplier = get_doc("suppliers", po["supplier_id"])
    if not supplier or not belongs_to_store(supplier):
        raise ValueError("Supplier missing")
    lines = po.get("lines", [])
    if message and message.strip():
        text = message.strip()
    elif lang == "ur":
        body_lines = [f"السلام علیکم {supplier['name']}،"]
        body_lines.append(f"آرڈر {po_id}:")
        for l in lines:
            body_lines.append(f"- {l.get('name')} × {l['qty']}")
        body_lines.append(f"کل: Rs {po.get('totals')}")
        body_lines.append("براہ کرم تصدیق کریں۔ — VIZENT")
        text = "\n".join(body_lines)
    else:
        body_lines = [f"Assalam o Alaikum {supplier['name']},"]
        body_lines.append(f"Purchase order {po_id}:")
        for l in lines:
            body_lines.append(f"- {l.get('name')} x {l['qty']} @ Rs {l['unit_price']}")
        body_lines.append(f"Total: Rs {po.get('totals')}")
        body_lines.append("Please confirm. — VIZENT")
        text = "\n".join(body_lines)

    default_phone = supplier.get("whatsapp") or supplier.get("phone") or ""
    phone_digits = _digits_phone(phone) or _digits_phone(default_phone)
    wa = f"https://wa.me/{phone_digits}?text={quote(text)}" if phone_digits else None
    result = {
        "po_id": po_id,
        "message": text,
        "wa_me_link": wa,
        "lang": lang,
        "phone": phone_digits or None,
        "supplier_name": supplier.get("name"),
        "is_demo": current_workspace() == "demo",
    }
    log_agent_run(
        agent="supplier",
        action="draft_supplier_message",
        inputs={"po_id": po_id, "lang": lang, "phone_override": bool(phone)},
        outputs={"has_link": bool(wa)},
        reason="WhatsApp-ready order draft (human must tap send)",
    )
    return result


def update_purchase_order(
    po_id: str,
    *,
    lines: list[dict[str, Any]] | None = None,
    supplier_id: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    po = get_doc("purchase_orders", po_id)
    if not po or not belongs_to_store(po):
        raise ValueError(f"PO not found: {po_id}")
    if po.get("status") not in ("draft", "pending_approval"):
        raise ValueError(f"Only draft orders can be edited (status={po.get('status')})")

    patch: dict[str, Any] = {"updated_at": utcnow().isoformat()}
    if supplier_id:
        sup = get_doc("suppliers", supplier_id)
        if not sup or not belongs_to_store(sup):
            raise ValueError("Supplier not found")
        patch["supplier_id"] = supplier_id
        patch["supplier_name"] = sup.get("name")
    if lines is not None:
        if not lines:
            raise ValueError("Order must have at least one line")
        cleaned = []
        for l in lines:
            qty = float(l.get("qty") or 0)
            price = float(l.get("unit_price") or 0)
            if qty <= 0:
                raise ValueError(f"Invalid qty for {l.get('name') or l.get('sku') or 'line'}")
            cleaned.append(
                {
                    "product_id": l.get("product_id"),
                    "sku": l.get("sku"),
                    "name": l.get("name"),
                    "qty": qty,
                    "unit_price": price,
                    "line_total": round(qty * price, 2),
                }
            )
        patch["lines"] = cleaned
        patch["totals"] = round(sum(x["line_total"] for x in cleaned), 2)
    if notes is not None:
        patch["notes"] = notes

    set_doc("purchase_orders", po_id, patch, merge=True)
    updated = get_doc("purchase_orders", po_id) or {}
    log_agent_run(
        agent="supplier",
        action="update_purchase_order",
        inputs={"po_id": po_id},
        outputs={"totals": updated.get("totals"), "lines": len(updated.get("lines") or [])},
        reason="Human edited draft PO before send",
        actor="manager",
    )
    return {"id": po_id, **updated}


def reject_purchase_order(po_id: str, *, decided_by: str = "manager", reason: str = "") -> dict[str, Any]:
    po = get_doc("purchase_orders", po_id)
    if not po:
        raise ValueError(f"PO not found: {po_id}")
    if po.get("status") not in ("draft", "pending_approval"):
        raise ValueError(f"PO {po_id} cannot be rejected (status={po.get('status')})")
    set_doc(
        "purchase_orders",
        po_id,
        {
            "status": "rejected",
            "rejected_by": decided_by,
            "rejected_at": utcnow().isoformat(),
            "reject_reason": reason or "Rejected by manager",
        },
        merge=True,
    )
    return {"po_id": po_id, "status": "rejected"}


def approve_and_send_po(
    po_id: str,
    approved_by: str = "manager",
    *,
    phone: str | None = None,
    message: str | None = None,
    lang: str = "en",
) -> dict[str, Any]:
    # Allow re-approve only for draft/pending; use unique key including phone so edits still work after reject
    po = get_doc("purchase_orders", po_id)
    if not po:
        raise ValueError(f"PO not found: {po_id}")
    if po.get("status") not in ("draft", "pending_approval"):
        raise ValueError(f"PO {po_id} not approvable (status={po.get('status')})")

    key = make_idempotency_key("approve_po", po_id, phone or "", (message or "")[:40])
    cached = already_done(key)
    if cached:
        return cached["result"]

    msg = draft_supplier_message(po_id, lang=lang, phone=phone, message=message)
    if not msg.get("wa_me_link") and not (phone or msg.get("phone")):
        raise ValueError("No WhatsApp number — enter a phone (e.g. 923001234567) before sending")

    set_doc(
        "purchase_orders",
        po_id,
        {
            "status": "sent",
            "approved_by": approved_by,
            "approved_at": utcnow().isoformat(),
            "whatsapp_link": msg.get("wa_me_link"),
            "sent_phone": msg.get("phone"),
            "sent_message": msg.get("message"),
        },
    )
    appr_id = str(uuid.uuid4())
    set_doc(
        "approvals",
        appr_id,
        {
            "action": "approve_and_send_po",
            "payload": {"po_id": po_id, "phone": msg.get("phone")},
            "requested_by_agent": "replenishment",
            "status": "approved",
            "decided_by": approved_by,
            "decided_at": utcnow().isoformat(),
            "is_demo": True,
        },
        merge=False,
    )
    result = {"po_id": po_id, "status": "sent", "whatsapp": msg, "approval_id": appr_id}
    mark_done(key, result)
    log_agent_run(
        agent="supplier",
        action="approve_and_send_po",
        inputs={"po_id": po_id, "phone": msg.get("phone")},
        outputs={"status": "sent", "has_wa": bool(msg.get("wa_me_link"))},
        reason="Human approved PO; WhatsApp link ready",
        actor=approved_by,
    )
    return result
