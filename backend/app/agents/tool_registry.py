"""Tools the LLM may call — deterministic code only mutates via approval-gated tools."""

from __future__ import annotations

import json
from typing import Any, Callable

from app.tools import inventory, orders, payables
from app.tools.receiving import list_exceptions
from app.tools.verifier import control_tower_snapshot, run_verifier

# Read / draft tools are auto. Commit tools return approval_required payloads.


TOOL_DECLS = [
    {
        "name": "get_business_health",
        "description": "Control Tower snapshot: stock value, stockout risk, open POs, overdue payables, exceptions.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_low_stock",
        "description": "List products at stockout risk with qty and days of cover.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_inventory",
        "description": "Inventory with stock and days of cover. Optional low_stock_only.",
        "parameters": {
            "type": "object",
            "properties": {"low_stock_only": {"type": "boolean"}},
            "required": [],
        },
    },
    {
        "name": "search_products",
        "description": "Find a product by English/Urdu/Roman name or SKU (e.g. oil, dahi, chawal, YOG-1KG).",
        "parameters": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "list_payables",
        "description": "Open payables / who we owe, with due dates and overdue flags.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "list_suppliers",
        "description": "List suppliers with lead time, phone/WhatsApp, and reliability.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "create_supplier",
        "description": "Add a supplier (name required; WhatsApp/phone optional). Does not send messages.",
        "parameters": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "whatsapp": {"type": "string"},
                "phone": {"type": "string"},
                "city": {"type": "string"},
                "lead_time_days": {"type": "integer"},
            },
            "required": ["name"],
        },
    },
    {
        "name": "create_manual_po",
        "description": "Create a draft purchase order for a supplier with named lines (qty + unit_price). Does NOT send — needs human approval.",
        "parameters": {
            "type": "object",
            "properties": {
                "supplier_id": {"type": "string"},
                "lines": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "qty": {"type": "number"},
                            "unit_price": {"type": "number"},
                            "sku": {"type": "string"},
                        },
                        "required": ["name", "qty", "unit_price"],
                    },
                },
            },
            "required": ["supplier_id", "lines"],
        },
    },
    {
        "name": "compare_suppliers_for_product",
        "description": "Compare suppliers for a product_id (price, lead time, reliability). Requires product_id from search_products or inventory.",
        "parameters": {
            "type": "object",
            "properties": {"product_id": {"type": "string"}},
            "required": ["product_id"],
        },
    },
    {
        "name": "compare_oil_suppliers",
        "description": "Compare cooking oil suppliers when the store has oil (demo PRD-001 or search hit). Prefer search_products + compare_suppliers_for_product on own stores.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "list_open_pos",
        "description": "List draft/sent purchase orders.",
        "parameters": {
            "type": "object",
            "properties": {"status": {"type": "string"}},
            "required": [],
        },
    },
    {
        "name": "list_exceptions",
        "description": "Open business exceptions needing attention.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "draft_replenishment_pos",
        "description": "Draft purchase orders for low-stock items. Does NOT send — needs human approval. Returns drafts plus empty_reason/hint when none.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "request_approve_po",
        "description": "Ask the human to approve and send a draft PO (approval card; does not send alone).",
        "parameters": {
            "type": "object",
            "properties": {"po_id": {"type": "string"}},
            "required": ["po_id"],
        },
    },
    {
        "name": "draft_whatsapp_for_po",
        "description": "Create WhatsApp wa.me link for a PO. Optional phone override. Human must tap send.",
        "parameters": {
            "type": "object",
            "properties": {
                "po_id": {"type": "string"},
                "lang": {"type": "string", "enum": ["en", "ur"]},
                "phone": {"type": "string"},
            },
            "required": ["po_id"],
        },
    },
    {
        "name": "draft_whatsapp_for_supplier",
        "description": "Create a WhatsApp greeting link for a supplier (no PO required). Human must tap send.",
        "parameters": {
            "type": "object",
            "properties": {
                "supplier_id": {"type": "string"},
                "lang": {"type": "string", "enum": ["en", "ur"]},
                "phone": {"type": "string"},
                "message": {"type": "string"},
            },
            "required": ["supplier_id"],
        },
    },
    {
        "name": "request_record_payment",
        "description": "Ask human to approve recording a payment for a payable.",
        "parameters": {
            "type": "object",
            "properties": {"payable_id": {"type": "string"}},
            "required": ["payable_id"],
        },
    },
    {
        "name": "run_verifier",
        "description": "Run Verifier agent consistency checks and create exceptions.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "get_value_ledger",
        "description": "PKR caught/saved on Value Ledger (overcharges, shortages, arithmetic errors, claims).",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
    {
        "name": "list_claims",
        "description": "List supplier claims / credit-note drafts.",
        "parameters": {"type": "object", "properties": {}, "required": []},
    },
]


def _compare_product(product_id: str) -> Any:
    from app.core.db import get_doc, query_for_store
    from app.core.store_ctx import belongs_to_store

    if not product_id:
        return {"rows": [], "hint": "Pass a product_id from search_products first."}
    items = [i for i in query_for_store("supplier_items") if i.get("product_id") == product_id]
    rows = []
    for si in items:
        s = get_doc("suppliers", si["supplier_id"])
        if not s or not belongs_to_store(s):
            continue
        rows.append(
            {
                "supplier_id": s.get("id"),
                "supplier": s.get("name"),
                "phone": s.get("whatsapp") or s.get("phone"),
                "agreed_price": si.get("agreed_price"),
                "lead_time_days": s.get("lead_time_days"),
                "reliability": s.get("reliability_score"),
            }
        )
    rows.sort(key=lambda r: float(r.get("agreed_price") or 9999))
    if not rows:
        return {
            "rows": [],
            "product_id": product_id,
            "hint": "No supplier prices linked for this product — add a supplier and create an order on Orders.",
        }
    return rows


def _compare_oil_suppliers() -> Any:
    """Demo-friendly oil compare; falls back to search on own stores."""
    from app.core.db import get_doc
    from app.core.store_ctx import current_workspace

    if current_workspace() == "demo" and get_doc("products", "PRD-001"):
        return _compare_product("PRD-001")
    hits = inventory.search_products("oil")[:5]
    if not hits:
        hits = inventory.search_products("teli")[:5]
    if not hits:
        return {
            "rows": [],
            "hint": "No oil products in this store yet — add a supplier and create an order on Orders.",
        }
    return _compare_product(str(hits[0].get("id")))


HANDLERS: dict[str, Callable[..., Any]] = {
    "get_business_health": lambda **_: control_tower_snapshot()["strip"],
    "get_low_stock": lambda **_: inventory.get_low_stock()[:12],
    "get_inventory": lambda low_stock_only=False, **_: inventory.get_inventory(bool(low_stock_only))[:40],
    "search_products": lambda query="", **_: inventory.search_products(str(query))[:12],
    "list_payables": lambda **_: payables.weekly_payment_plan()[:15],
    "list_suppliers": lambda **_: [
        {
            "id": s.get("id"),
            "name": s.get("name"),
            "city": s.get("city"),
            "lead_time_days": s.get("lead_time_days"),
            "reliability": s.get("reliability_score"),
            "phone": s.get("whatsapp") or s.get("phone"),
        }
        for s in orders.list_suppliers()
    ],
    "compare_oil_suppliers": lambda **_: _compare_oil_suppliers(),
    "compare_suppliers_for_product": lambda product_id="", **_: _compare_product(str(product_id or "")),
    "list_open_pos": lambda status=None, **_: orders.list_purchase_orders(status)[:15],
    "list_exceptions": lambda **_: list_exceptions("open")[:12],
    "create_supplier": lambda name, whatsapp=None, phone=None, city=None, lead_time_days=2, **_: orders.create_supplier(
        name=str(name),
        whatsapp=whatsapp,
        phone=phone,
        city=city,
        lead_time_days=int(lead_time_days or 2),
    ),
    "create_manual_po": lambda supplier_id, lines=None, **_: orders.create_manual_purchase_order(
        supplier_id=str(supplier_id),
        lines=list(lines or []),
    ),
    "draft_replenishment_pos": lambda **_: orders.draft_purchase_orders_for_low_stock(),
    "draft_whatsapp_for_po": lambda po_id, lang="en", phone=None, **_: orders.draft_supplier_message(
        po_id, lang=lang, phone=phone
    ),
    "draft_whatsapp_for_supplier": lambda supplier_id, lang="en", phone=None, message=None, **_: orders.draft_supplier_contact(
        str(supplier_id), lang=lang, phone=phone, message=message
    ),
    "run_verifier": lambda **_: run_verifier(),
    "get_value_ledger": lambda **_: __import__("app.tools.value_ledger", fromlist=["snapshot"]).snapshot(),
    "list_claims": lambda **_: __import__("app.tools.claims", fromlist=["list_claims"]).list_claims()[:15],
}


def run_tool(name: str, args: dict[str, Any] | None = None) -> dict[str, Any]:
    args = args or {}
    if name == "request_approve_po":
        po_id = args.get("po_id")
        po = next((p for p in orders.list_purchase_orders() if p.get("id") == po_id), None)
        return {
            "approval_required": True,
            "approval": {
                "action": "approve_and_send_po",
                "po_id": po_id,
                "summary": f"Approve & WhatsApp send · {po_id}",
                "status": "waiting_for_approval",
                "preview": po,
            },
            "message": "Waiting for your approval before sending this order.",
        }
    if name == "request_record_payment":
        pay_id = args.get("payable_id")
        return {
            "approval_required": True,
            "approval": {
                "action": "record_payment",
                "payable_id": pay_id,
                "summary": f"Approve payment · {pay_id}",
                "status": "waiting_for_approval",
            },
            "message": "Waiting for your approval before recording payment.",
        }
    fn = HANDLERS.get(name)
    if not fn:
        return {"error": f"Unknown tool {name}"}
    try:
        result = fn(**args)
        return {"ok": True, "result": result}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}


def decls_for_gemini() -> list[dict[str, Any]]:
    out = []
    for t in TOOL_DECLS:
        out.append(
            {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            }
        )
    return out


def summarize_tool_result(name: str, payload: dict[str, Any]) -> str:
    return json.dumps(payload, default=str)[:6000]
