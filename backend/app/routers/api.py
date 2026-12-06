"""Public API routes — data via tools only."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, File, Header, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.core.db import delete_doc, get_doc, query_for_store, set_doc, utcnow
from app.core.store_ctx import DEMO_STORE_ID, belongs_to_store, current_workspace, with_store_fields
from app.routers.auth import require_user
from app.tools import inventory, orders, payables, receiving
from app.tools.receiving import process_extracted_invoice, approve_invoice_and_receive

router = APIRouter(prefix="/api", tags=["api"])

MUTATOR_ROLES = {"owner", "manager", "purchasing", "receiver", "accountant"}


def _bind_store(authorization: str | None) -> dict[str, Any]:
    """Require a signed-in session and bind tools to that store."""
    return require_user(authorization)


def _require_mutator(authorization: str | None) -> dict[str, Any]:
    user = require_user(authorization)
    role = (user.get("role") or "").lower()
    if role not in MUTATOR_ROLES and role != "platform_admin":
        raise HTTPException(403, "Your role cannot perform this action")
    return user


def _demo_flag() -> bool:
    return current_workspace() == "demo"


class ApprovePOBody(BaseModel):
    approved_by: str = "manager"
    phone: str | None = None
    message: str | None = None
    lang: str = "en"


class DraftMsgBody(BaseModel):
    lang: str = "en"
    phone: str | None = None
    message: str | None = None


class UpdatePOBody(BaseModel):
    lines: list[dict[str, Any]] | None = None
    supplier_id: str | None = None
    notes: str | None = None


class RejectPOBody(BaseModel):
    decided_by: str = "manager"
    reason: str = ""


class ReceiptBody(BaseModel):
    lines: list[dict[str, Any]]
    decided_by: str = "receiver"


class ApproveInvoiceBody(BaseModel):
    corrected_lines: list[dict[str, Any]] | None = None
    decided_by: str = "manager"


class PaymentBody(BaseModel):
    amount: float | None = None
    decided_by: str = "owner"


class ChatBody(BaseModel):
    message: str
    locale: str = "en"
    history: list[dict[str, str]] = Field(default_factory=list)


class ClaimApproveBody(BaseModel):
    decided_by: str = "manager"


class ClaimDraftBody(BaseModel):
    invoice_id: str


class InvoicePatchBody(BaseModel):
    po_id: str | None = None
    clear_image: bool = False
    extracted_lines: list[dict[str, Any]] | None = None
    load_lines_from_po: bool = False


class CreateSupplierBody(BaseModel):
    name: str
    whatsapp: str | None = None
    phone: str | None = None
    city: str | None = None
    lead_time_days: int = 2
    payment_terms_days: int = 14
    reliability_score: float = 0.8


class ManualPOLine(BaseModel):
    name: str
    qty: float
    unit_price: float
    sku: str | None = None
    product_id: str | None = None


class CreatePOBody(BaseModel):
    supplier_id: str
    lines: list[ManualPOLine]


@router.get("/inventory")
def api_inventory(low_stock: bool = False, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    try:
        items = inventory.get_inventory(low_stock_only=low_stock)
        return {"items": items, "is_demo": _demo_flag(), "empty": len(items) == 0}
    except Exception as e:
        raise HTTPException(503, f"Data unavailable: {e}") from e


@router.get("/suppliers")
def api_suppliers(authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    items = orders.list_suppliers()
    return {"items": items, "is_demo": _demo_flag(), "empty": len(items) == 0}


@router.post("/suppliers")
def api_create_supplier(body: CreateSupplierBody, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    try:
        supplier = orders.create_supplier(
            name=body.name,
            whatsapp=body.whatsapp,
            phone=body.phone,
            city=body.city,
            lead_time_days=body.lead_time_days,
            payment_terms_days=body.payment_terms_days,
            reliability_score=body.reliability_score,
        )
        return {"supplier": supplier, "is_demo": _demo_flag()}
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/suppliers/{supplier_id}")
def api_supplier(supplier_id: str, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    s = get_doc("suppliers", supplier_id)
    if not s or not belongs_to_store(s):
        raise HTTPException(404, "Supplier not found")
    items = [i for i in query_for_store("supplier_items") if i.get("supplier_id") == supplier_id]
    return {"supplier": s, "items": items, "is_demo": _demo_flag()}


@router.post("/suppliers/{supplier_id}/whatsapp-draft")
def api_supplier_wa_draft(
    supplier_id: str,
    body: DraftMsgBody,
    authorization: str | None = Header(default=None),
):
    _bind_store(authorization)
    try:
        return orders.draft_supplier_contact(
            supplier_id, lang=body.lang, phone=body.phone, message=body.message
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/purchase-orders")
def api_pos(status: str | None = None, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    items = orders.list_purchase_orders(status)
    return {"items": items, "is_demo": _demo_flag(), "empty": len(items) == 0}


@router.post("/purchase-orders")
def api_create_po(body: CreatePOBody, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    try:
        po = orders.create_manual_purchase_order(
            supplier_id=body.supplier_id,
            lines=[line.model_dump() for line in body.lines],
        )
        return {"po": po, "is_demo": _demo_flag()}
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/purchase-orders/draft-replenishment")
def api_draft_replenishment(authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    result = orders.draft_purchase_orders_for_low_stock()
    return {**result, "is_demo": _demo_flag()}


@router.get("/purchase-orders/{po_id}")
def api_po_detail(po_id: str, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    po = get_doc("purchase_orders", po_id)
    if not po or not belongs_to_store(po):
        raise HTTPException(404, "Purchase order not found")
    supplier = get_doc("suppliers", po.get("supplier_id") or "") if po.get("supplier_id") else None
    if supplier and not belongs_to_store(supplier):
        supplier = None
    return {"po": po, "supplier": supplier, "is_demo": _demo_flag()}


@router.patch("/purchase-orders/{po_id}")
def api_update_po(po_id: str, body: UpdatePOBody, authorization: str | None = Header(default=None)):
    user = _require_mutator(authorization)
    try:
        return orders.update_purchase_order(
            po_id,
            lines=body.lines,
            supplier_id=body.supplier_id,
            notes=body.notes,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/purchase-orders/{po_id}/reject")
def api_reject_po(po_id: str, body: RejectPOBody, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    try:
        return orders.reject_purchase_order(po_id, decided_by=body.decided_by, reason=body.reason)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/purchase-orders/{po_id}/approve")
def api_approve_po(po_id: str, body: ApprovePOBody, authorization: str | None = Header(default=None)):
    user = _require_mutator(authorization)
    try:
        return orders.approve_and_send_po(
            po_id,
            approved_by=body.approved_by or user.get("email") or "manager",
            phone=body.phone,
            message=body.message,
            lang=body.lang,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/purchase-orders/{po_id}/whatsapp-draft")
def api_wa_draft(po_id: str, body: DraftMsgBody):
    try:
        return orders.draft_supplier_message(
            po_id, lang=body.lang, phone=body.phone, message=body.message
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/payables")
def api_payables(status: str | None = None, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    items = payables.list_payables(status)
    return {
        "items": items,
        "plan": payables.weekly_payment_plan(),
        "is_demo": _demo_flag(),
        "empty": len(items) == 0,
    }


@router.post("/payables/{payable_id}/pay")
def api_pay(payable_id: str, body: PaymentBody, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    try:
        return payables.record_payment(payable_id, amount=body.amount, decided_by=body.decided_by)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/exceptions")
def api_exceptions(status: str | None = "open", authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    return {"items": receiving.list_exceptions(status), "is_demo": _demo_flag()}


@router.get("/activity")
def api_activity(limit: int = 100, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    rows = query_for_store("agent_runs", limit=limit)
    rows = [r for r in rows if r.get("level") != "technical"]
    rows.sort(key=lambda r: r.get("timestamp", ""), reverse=True)
    return {"items": rows[:limit], "is_demo": _demo_flag()}


@router.get("/approvals/inbox")
def api_approvals_inbox(authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    pos = [
        p
        for p in orders.list_purchase_orders()
        if p.get("status") in ("draft", "pending_approval")
    ]
    invoices = [
        i
        for i in query_for_store("invoices")
        if i.get("status") in ("uploaded", "needs_review", "matched")
    ]
    overdue = [p for p in payables.list_payables() if p.get("overdue")]
    from app.tools.claims import list_claims

    claims = [c for c in list_claims() if c.get("status") in ("draft", "pending_approval")]
    return {
        "purchase_orders": pos,
        "invoices": invoices,
        "overdue_payables": overdue,
        "claims": claims,
        "count": len(pos) + len(invoices) + len(overdue) + len(claims),
        "is_demo": _demo_flag(),
    }


@router.get("/invoices")
def api_invoices(authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    rows = query_for_store("invoices")
    return {"items": rows, "is_demo": _demo_flag(), "empty": len(rows) == 0}


@router.get("/invoices/{invoice_id}")
def api_invoice(invoice_id: str, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    inv = get_doc("invoices", invoice_id)
    if not inv or not belongs_to_store(inv):
        raise HTTPException(404, "Invoice not found")
    return {"invoice": inv, "is_demo": _demo_flag()}


def _dbg(hypothesis_id: str, location: str, message: str, data: dict[str, Any]) -> None:
    # #region agent log
    try:
        import json
        from pathlib import Path
        from time import time

        Path("/mnt/c/Users/Abdul/Desktop/Vizent/.cursor").mkdir(parents=True, exist_ok=True)
        with open("/mnt/c/Users/Abdul/Desktop/Vizent/.cursor/debug-67c5f4.log", "a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {
                        "sessionId": "67c5f4",
                        "runId": "pre-fix",
                        "hypothesisId": hypothesis_id,
                        "location": location,
                        "message": message,
                        "data": data,
                        "timestamp": int(time() * 1000),
                    }
                )
                + "\n"
            )
    except Exception:
        pass
    # #endregion


@router.post("/invoices/upload")
async def api_upload_invoice(
    file: UploadFile = File(...),
    po_id: str | None = Query(default=None),
    authorization: str | None = Header(default=None),
):
    user = _require_mutator(authorization)
    allowed = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
    mime = (file.content_type or "application/octet-stream").lower()
    if mime not in allowed:
        raise HTTPException(400, "Only JPEG, PNG, WebP, or PDF invoices are allowed")
    raw = await file.read()
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(400, "File too large (max 8 MB)")

    # Prefer explicit PO; demo may default to planted PO only for demo workspace
    linked_po = (po_id or "").strip() or None
    if not linked_po and current_workspace() == "demo":
        linked_po = "PO-DEMO-OIL-001"
    if not linked_po:
        raise HTTPException(400, "Select a purchase order before uploading an invoice")

    po = get_doc("purchase_orders", linked_po)
    po_ok = bool(po) and belongs_to_store(po)
    _dbg(
        "A,B,D",
        "api.py:upload",
        "upload_bind",
        {
            "po_id_param": po_id,
            "linked_po": linked_po,
            "store_id": user.get("store_id"),
            "workspace": user.get("workspace"),
            "po_exists": bool(po),
            "po_belongs": po_ok,
            "po_status": (po or {}).get("status"),
            "mime": mime,
            "bytes": len(raw),
        },
    )
    if not po_ok:
        raise HTTPException(
            400,
            f"No purchase order found for this store ({linked_po}). Pick an open PO, then upload.",
        )

    inv_id = f"INV-UP-{uuid.uuid4().hex[:8].upper()}"
    extracted = None
    source = "fallback_planted"
    image_url = "/demo/invoice-clean.png"
    try:
        from app.tools.vision import extract_invoice_from_image, encode_preview_data_url

        vision = extract_invoice_from_image(
            image_bytes=raw, mime_type=mime if mime.startswith("image/") else "image/jpeg"
        )
        extracted = vision["extracted_json"]
        source = "gemini_vision"
        image_url = encode_preview_data_url(raw, mime if mime.startswith("image/") else "image/jpeg")
        # Empty vision on demo → planted lines so match still works
        if current_workspace() == "demo" and not (extracted or {}).get("lines"):
            planted = get_doc("invoices", "INV-DEMO-PLANTED")
            if planted and belongs_to_store(planted) and (planted.get("extracted_json") or {}).get("lines"):
                extracted = planted["extracted_json"]
                source = "gemini_vision+demo_planted_lines"
                _dbg("C", "api.py:upload", "empty_vision_used_planted_lines", {"invoice_id": inv_id})
    except Exception as exc:  # noqa: BLE001
        planted = get_doc("invoices", "INV-DEMO-PLANTED")
        if current_workspace() == "demo" and planted and belongs_to_store(planted):
            from app.tools.vision import encode_preview_data_url as _enc

            extracted = planted.get("extracted_json")
            image_url = _enc(raw, mime) if mime.startswith("image/") else "/demo/invoice-clean.png"
            source = f"fallback_planted ({exc})"
            _dbg("C", "api.py:upload", "extract_fallback", {"error": str(exc)[:200], "has_planted": bool(extracted)})
        else:
            _dbg("C", "api.py:upload", "extract_fail", {"error": str(exc)[:200]})
            raise HTTPException(400, f"Could not read invoice ({exc})") from exc

    if not extracted:
        raise HTTPException(500, "Could not extract invoice and no planted fallback available")

    set_doc(
        "invoices",
        inv_id,
        with_store_fields(
            {
                "image_url": image_url,
                "extracted_json": extracted,
                "confidence": extracted.get("confidence"),
                "match_result": None,
                "status": "uploaded",
                "po_id": linked_po,
                "extraction_source": source,
                "created_at": utcnow().isoformat(),
            }
        ),
        merge=False,
    )
    _dbg(
        "A,C",
        "api.py:upload",
        "upload_saved",
        {
            "invoice_id": inv_id,
            "po_id": linked_po,
            "source": source,
            "line_count": len((extracted or {}).get("lines") or []),
            "product_ids": [l.get("product_id") for l in ((extracted or {}).get("lines") or [])],
        },
    )
    return {"invoice_id": inv_id, "extraction_source": source, "invoice": get_doc("invoices", inv_id)}


@router.patch("/invoices/{invoice_id}")
def api_patch_invoice(
    invoice_id: str, body: InvoicePatchBody, authorization: str | None = Header(default=None)
):
    _require_mutator(authorization)
    inv = get_doc("invoices", invoice_id)
    if not inv or not belongs_to_store(inv):
        raise HTTPException(404, "Invoice not found")
    patch: dict[str, Any] = {}
    po_id = body.po_id if body.po_id is not None else inv.get("po_id")
    if body.po_id is not None:
        po = get_doc("purchase_orders", body.po_id)
        if not po or not belongs_to_store(po):
            raise HTTPException(400, "Purchase order not found for this store")
        patch["po_id"] = body.po_id
    if body.clear_image:
        patch["image_url"] = None
        _dbg("E", "api.py:patch_invoice", "clear_image", {"invoice_id": invoice_id})
    if body.load_lines_from_po:
        po = get_doc("purchase_orders", po_id) if po_id else None
        if not po or not belongs_to_store(po):
            raise HTTPException(400, "Link a purchase order first, then load its lines")
        extracted = dict(inv.get("extracted_json") or {})
        extracted["lines"] = [
            {
                "product_id": l.get("product_id"),
                "sku": l.get("sku"),
                "name": l.get("name"),
                "qty": l.get("qty"),
                "unit_price": l.get("unit_price"),
                "line_total": l.get("line_total")
                or round(float(l.get("qty") or 0) * float(l.get("unit_price") or 0), 2),
                "confidence": 1.0,
            }
            for l in (po.get("lines") or [])
        ]
        if not extracted.get("grand_total"):
            extracted["grand_total"] = round(
                sum(float(l.get("line_total") or 0) for l in extracted["lines"]), 2
            )
        if not extracted.get("supplier"):
            extracted["supplier"] = po.get("supplier_name")
        patch["extracted_json"] = extracted
        patch["status"] = "uploaded"
        patch["match_result"] = None
        patch["exception_ids"] = []
    elif body.extracted_lines is not None:
        if not body.extracted_lines:
            raise HTTPException(400, "extracted_lines cannot be empty")
        extracted = dict(inv.get("extracted_json") or {})
        cleaned = []
        for l in body.extracted_lines:
            qty = float(l.get("qty") or 0)
            price = float(l.get("unit_price") or 0)
            cleaned.append(
                {
                    "product_id": l.get("product_id"),
                    "sku": l.get("sku"),
                    "name": l.get("name"),
                    "qty": qty,
                    "unit_price": price,
                    "line_total": float(l.get("line_total") or round(qty * price, 2)),
                    "confidence": float(l.get("confidence") or 0.9),
                }
            )
        extracted["lines"] = cleaned
        patch["extracted_json"] = extracted
    if not patch:
        raise HTTPException(400, "Nothing to update")
    set_doc("invoices", invoice_id, patch, merge=True)
    return {"invoice": get_doc("invoices", invoice_id)}


@router.delete("/invoices/{invoice_id}")
def api_delete_invoice(invoice_id: str, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    inv = get_doc("invoices", invoice_id)
    if not inv or not belongs_to_store(inv):
        raise HTTPException(404, "Invoice not found")
    if inv.get("status") == "posted":
        raise HTTPException(400, "Posted invoices cannot be deleted")
    if invoice_id == "INV-DEMO-PLANTED" and current_workspace() == "demo":
        # Keep planted shell; clear upload artifacts only
        set_doc(
            "invoices",
            invoice_id,
            {
                "match_result": None,
                "exception_ids": [],
                "status": "uploaded",
                "image_url": "/demo/invoice-clean.svg",
            },
            merge=True,
        )
        _dbg("E", "api.py:delete_invoice", "reset_planted", {"invoice_id": invoice_id})
        return {"ok": True, "reset": True, "invoice_id": invoice_id}
    delete_doc("invoices", invoice_id)
    _dbg("E", "api.py:delete_invoice", "deleted", {"invoice_id": invoice_id})
    return {"ok": True, "deleted": True, "invoice_id": invoice_id}


@router.post("/invoices/{invoice_id}/match")
def api_match_invoice(invoice_id: str, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    inv = get_doc("invoices", invoice_id)
    if not inv:
        raise HTTPException(404, "Invoice not found")
    extracted = inv.get("extracted_json")
    po_id = inv.get("po_id")
    po = get_doc("purchase_orders", po_id) if po_id else None
    _dbg(
        "A,C,D",
        "api.py:match",
        "match_precheck",
        {
            "invoice_id": invoice_id,
            "po_id": po_id,
            "has_extracted": bool(extracted),
            "po_exists": bool(po),
            "po_belongs": bool(po) and belongs_to_store(po),
            "line_product_ids": [l.get("product_id") for l in ((extracted or {}).get("lines") or [])],
        },
    )
    if not extracted or not po_id:
        raise HTTPException(400, "Invoice missing extraction or PO link")
    try:
        return process_extracted_invoice(invoice_id=invoice_id, extracted=extracted, po_id=po_id)
    except ValueError as e:
        _dbg("A,C", "api.py:match", "match_value_error", {"invoice_id": invoice_id, "po_id": po_id, "error": str(e)})
        raise HTTPException(400, str(e)) from e


@router.post("/invoices/{invoice_id}/approve")
def api_approve_invoice(
    invoice_id: str, body: ApproveInvoiceBody, authorization: str | None = Header(default=None)
):
    _require_mutator(authorization)
    try:
        return approve_invoice_and_receive(
            invoice_id=invoice_id,
            corrected_lines=body.corrected_lines,
            decided_by=body.decided_by,
        )
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/receiving/{po_id}/confirm")
def api_confirm_receipt(po_id: str, body: ReceiptBody, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    try:
        return receiving.confirm_goods_receipt(po_id=po_id, lines=body.lines, decided_by=body.decided_by)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/claims")
def api_claims(status: str | None = None, authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    from app.tools.claims import list_claims

    items = list_claims(status)
    return {"items": items, "is_demo": _demo_flag(), "empty": len(items) == 0}


@router.post("/claims/draft")
def api_draft_claim(body: ClaimDraftBody, authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    from app.tools.claims import draft_claim_from_invoice

    try:
        return draft_claim_from_invoice(body.invoice_id)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/claims/{claim_id}/whatsapp")
def api_claim_wa(claim_id: str, lang: str = "en"):
    from app.tools.claims import draft_claim_whatsapp

    try:
        return draft_claim_whatsapp(claim_id, lang=lang)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/claims/{claim_id}/approve")
def api_approve_claim(
    claim_id: str, body: ClaimApproveBody, authorization: str | None = Header(default=None)
):
    _require_mutator(authorization)
    from app.tools.claims import approve_claim

    try:
        return approve_claim(claim_id, decided_by=body.decided_by)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.get("/value-ledger")
def api_value_ledger(authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    from app.tools.value_ledger import snapshot

    return snapshot()


@router.get("/control-tower")
def api_control_tower(authorization: str | None = Header(default=None)):
    _bind_store(authorization)
    from app.tools.verifier import control_tower_snapshot

    return control_tower_snapshot()


@router.post("/verifier/run")
def api_verifier_run(authorization: str | None = Header(default=None)):
    _require_mutator(authorization)
    from app.tools.verifier import run_verifier

    return run_verifier()


@router.post("/assistant/chat")
def api_chat(body: ChatBody, authorization: str | None = Header(default=None)):
    user = _bind_store(authorization)
    from app.agents.orchestrator import handle_message

    return handle_message(
        body.message,
        locale=body.locale,
        history=body.history,
        store_name=user.get("store_name"),
        store_id=user.get("store_id"),
        workspace=user.get("workspace"),
    )


@router.post("/admin/seed")
def api_seed(authorization: str | None = Header(default=None)):
    """Reset + seed demo workspace — demo workspace + owner/manager only."""
    user = _require_mutator(authorization)
    role = (user.get("role") or "").lower()
    if role not in {"owner", "manager", "platform_admin"}:
        raise HTTPException(403, "Only owner or manager can re-seed demo data")
    if user.get("store_id") != DEMO_STORE_ID and user.get("workspace") != "demo":
        raise HTTPException(403, "Refresh store data is only available in the demo workspace")

    import importlib.util
    from pathlib import Path

    candidates = [
        Path("/app/scripts/seed.py"),
        Path(__file__).resolve().parents[2] / "scripts" / "seed.py",
        Path(__file__).resolve().parents[3] / "scripts" / "seed.py",
    ]
    for candidate in candidates:
        if candidate.exists():
            spec = importlib.util.spec_from_file_location("vizent_seed", candidate)
            mod = importlib.util.module_from_spec(spec)
            assert spec.loader
            spec.loader.exec_module(mod)
            return mod.seed(reset=True)
    raise HTTPException(500, "seed.py not found in image")
