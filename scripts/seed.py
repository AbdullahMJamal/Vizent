#!/usr/bin/env python3
"""Idempotent demo seed for VIZENT. Safe to re-run. Labels all rows is_demo=True."""

from __future__ import annotations

import math
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

os.environ.setdefault("GCP_PROJECT_ID", os.getenv("GCP_PROJECT_ID", "gdp-event-p5sm7m"))

from app.core.db import (  # noqa: E402
    batch_set,
    delete_collection,
    delete_doc,
    query_collection,
    set_doc,
    utcnow,
)
from app.core.firebase import init_firebase  # noqa: E402

STORE_ID = "store-demo-lahore"

# (sku, name, name_ur, category, unit, pack, shelf_days, reorder, par, base_price)
CATALOG_BASE = [
    ("OIL-5L", "Cooking Oil 5L", "کھانا پکانے کا تیل ۵ لیٹر", "oils", "bottle", 1, 365, 20, 60, 1850),
    ("OIL-1L", "Cooking Oil 1L", "کھانا پکانے کا تیل ۱ لیٹر", "oils", "bottle", 12, 365, 24, 72, 420),
    ("RICE-5KG", "Basmati Rice 5kg", "باسمتی چاول ۵ کلو", "grains", "bag", 1, 540, 15, 40, 1450),
    ("RICE-1KG", "Basmati Rice 1kg", "باسمتی چاول ۱ کلو", "grains", "bag", 10, 540, 20, 50, 320),
    ("FLOUR-10KG", "Wheat Flour 10kg", "آٹا ۱۰ کلو", "grains", "bag", 1, 180, 12, 36, 980),
    ("FLOUR-5KG", "Wheat Flour 5kg", "آٹا ۵ کلو", "grains", "bag", 1, 180, 15, 40, 510),
    ("SUGAR-1KG", "Sugar 1kg", "چینی ۱ کلو", "staples", "pack", 10, 720, 30, 80, 180),
    ("TEA-900G", "Black Tea 900g", "کالی چائے ۹۰۰ گرام", "beverages", "pack", 6, 540, 12, 36, 890),
    ("TEA-200G", "Black Tea 200g", "کالی چائے ۲۰۰ گرام", "beverages", "pack", 12, 540, 20, 48, 220),
    ("MILK-1L", "UHT Milk 1L", "دودھ ۱ لیٹر", "dairy", "carton", 12, 90, 40, 100, 260),
    ("YOG-1KG", "Yogurt 1kg", "دہی ۱ کلو", "dairy", "tub", 6, 21, 18, 40, 310),
    ("BISC-FAM", "Family Biscuits", "فیملی بسکٹ", "snacks", "pack", 24, 270, 30, 72, 95),
    ("SOAP-100", "Bath Soap 100g", "صابن ۱۰۰ گرام", "personal_care", "bar", 12, 720, 24, 60, 85),
    ("DETG-1KG", "Detergent 1kg", "ڈٹرجنٹ ۱ کلو", "household", "pack", 6, 720, 18, 48, 420),
    ("SHAM-200", "Shampoo 200ml", "شیمپو ۲۰۰ ملی", "personal_care", "bottle", 6, 540, 10, 30, 380),
    ("SALT-800", "Iodized Salt 800g", "نمک ۸۰۰ گرام", "staples", "pack", 12, 900, 20, 48, 70),
    ("DAL-1KG", "Masoor Dal 1kg", "مسور دال ۱ کلو", "grains", "pack", 10, 360, 15, 40, 290),
    ("GHEE-1KG", "Banaspati Ghee 1kg", "گھٰی ۱ کلو", "oils", "tin", 6, 360, 10, 30, 620),
    ("EGG-12", "Eggs Dozen", "انڈے درجن", "dairy", "tray", 5, 21, 20, 50, 420),
    ("BREAD-L", "Large Bread", "بڑی ڈبل روٹی", "bakery", "loaf", 10, 5, 25, 50, 160),
]

VARIANTS = [
    ("Premium", "پریمیم", 1.15),
    ("Value", "ویلیو", 0.88),
    ("Local", "لوکل", 0.95),
    ("Family Pack", "فیملی پیک", 1.05),
]


def build_products() -> list[dict]:
    products = []
    idx = 1
    for base in CATALOG_BASE:
        sku, name, name_ur, cat, unit, pack, shelf, reorder, par, price = base
        products.append(
            {
                "id": f"PRD-{idx:03d}",
                "sku": sku,
                "name": name,
                "name_ur": name_ur,
                "barcode": f"8901001{idx:05d}",
                "category": cat,
                "unit": unit,
                "pack_size": pack,
                "shelf_life_days": shelf,
                "reorder_point": reorder,
                "par_level": par,
                "list_price": price,
                "is_demo": True,
                "store_id": STORE_ID,
            }
        )
        idx += 1
        for vname, vur, mult in VARIANTS:
            products.append(
                {
                    "id": f"PRD-{idx:03d}",
                    "sku": f"{sku}-{vname[:3].upper()}",
                    "name": f"{name} ({vname})",
                    "name_ur": f"{name_ur} ({vur})",
                    "barcode": f"8901001{idx:05d}",
                    "category": cat,
                    "unit": unit,
                    "pack_size": pack,
                    "shelf_life_days": shelf,
                    "reorder_point": max(8, int(reorder * 0.9)),
                    "par_level": par,
                    "list_price": round(price * mult),
                    "is_demo": True,
                    "store_id": STORE_ID,
                }
            )
            idx += 1
            if len(products) >= 200:
                return products
    while len(products) < 200:
        i = len(products) + 1
        products.append(
            {
                "id": f"PRD-{i:03d}",
                "sku": f"GEN-{i:03d}",
                "name": f"Grocery Item {i}",
                "name_ur": f"جنرل آئٹم {i}",
                "barcode": f"8901999{i:05d}",
                "category": "general",
                "unit": "pcs",
                "pack_size": 1,
                "shelf_life_days": 365,
                "reorder_point": 10,
                "par_level": 30,
                "list_price": 100 + (i % 50) * 10,
                "is_demo": True,
                "store_id": STORE_ID,
            }
        )
    return products[:200]


SUPPLIERS = [
    {
        "id": "SUP-ALNOOR",
        "name": "Al-Noor Traders",
        "phone": "+923001112233",
        "whatsapp": "923001112233",
        "payment_terms_days": 14,
        "lead_time_days": 2,
        "reliability_score": 0.92,
        "city": "Lahore",
        "is_demo": True,
        "store_id": STORE_ID,
    },
    {
        "id": "SUP-KARACHI",
        "name": "Karachi Wholesale Mart",
        "phone": "+923224445566",
        "whatsapp": "923224445566",
        "payment_terms_days": 21,
        "lead_time_days": 3,
        "reliability_score": 0.85,
        "city": "Karachi",
        "is_demo": True,
        "store_id": STORE_ID,
    },
    {
        "id": "SUP-FAISAL",
        "name": "Faisalabad Kiryana Supply",
        "phone": "+923337778899",
        "whatsapp": "923337778899",
        "payment_terms_days": 7,
        "lead_time_days": 1,
        "reliability_score": 0.78,
        "city": "Faisalabad",
        "is_demo": True,
        "store_id": STORE_ID,
    },
    {
        "id": "SUP-RAWAL",
        "name": "Rawalpindi Fresh Distributors",
        "phone": "+923015556677",
        "whatsapp": "923015556677",
        "payment_terms_days": 10,
        "lead_time_days": 2,
        "reliability_score": 0.88,
        "city": "Rawalpindi",
        "is_demo": True,
        "store_id": STORE_ID,
    },
    {
        "id": "SUP-MULTAN",
        "name": "Multan Agro Foods",
        "phone": "+923218889900",
        "whatsapp": "923218889900",
        "payment_terms_days": 14,
        "lead_time_days": 4,
        "reliability_score": 0.7,
        "city": "Multan",
        "is_demo": True,
        "store_id": STORE_ID,
    },
]


def _reset_demo_runtime_state() -> dict[str, int]:
    """Wipe accumulated demo runtime docs so planted stockout works every time."""
    counts: dict[str, int] = {}
    # Full wipe of stock — seed recreates BATCH-SEED-* only
    counts["stock_batches"] = delete_collection("stock_batches")
    counts["goods_receipts"] = delete_collection("goods_receipts")
    counts["exceptions"] = delete_collection("exceptions")
    counts["claims"] = delete_collection("claims")
    counts["value_ledger"] = delete_collection("value_ledger")

    # Remove agent draft / leftover POs (keep identity of PO-DEMO by overwriting later)
    removed_pos = 0
    for po in query_collection("purchase_orders", limit=500):
        pid = po.get("id") or ""
        if pid == "PO-DEMO-OIL-001":
            continue
        if po.get("is_demo") or po.get("created_by_agent") or str(pid).startswith("PO-DRAFT-"):
            delete_doc("purchase_orders", pid)
            removed_pos += 1
    counts["purchase_orders_cleared"] = removed_pos

    # Clear idempotency so approve flows can re-run after reseed
    cleared_idem = 0
    for row in query_collection("idempotency_keys", limit=500):
        rid = row.get("id") or ""
        delete_doc("idempotency_keys", rid)
        cleared_idem += 1
    counts["idempotency_keys"] = cleared_idem

    # Reset planted payable that may have been marked paid
    for pay_id in ("PAY-OPEN-001", "PAY-OVERDUE-001", "PAY--PLANTED"):
        try:
            delete_doc("payables", pay_id)
        except Exception:  # noqa: BLE001
            pass
    return counts


def seed(reset: bool = False) -> dict:
    init_firebase()
    products = build_products()
    today = date.today()
    reset_counts = _reset_demo_runtime_state()

    set_doc(
        "stores",
        STORE_ID,
        {
            "name": "VIZENT Demo Store — Gulberg, Lahore",
            "name_ur": "ویزینٹ ڈیمو سٹور — گلبرگ، لاہور",
            "city": "Lahore",
            "currency": "PKR",
            "is_demo": True,
        },
        merge=False,
    )

    batch_set([("products", p["id"], p) for p in products])
    batch_set([("suppliers", s["id"], s) for s in SUPPLIERS])

    oil = next(p for p in products if p["sku"] == "OIL-5L")
    rice = next(p for p in products if p["sku"] == "RICE-5KG")
    sugar = next(p for p in products if p["sku"] == "SUGAR-1KG")

    # supplier_items — vary prices; Al-Noor cheapest for cooking oil
    writes = []
    for i, p in enumerate(products):
        for j, s in enumerate(SUPPLIERS):
            base = float(p["list_price"])
            adj = 1.0 + (j * 0.03) - (0.04 if s["id"] == "SUP-ALNOOR" and p["category"] in ("oils", "staples") else 0)
            agreed = round(base * adj, 2)
            last = agreed
            history = [round(agreed * (1 - 0.02 + k * 0.01), 2) for k in range(4)]
            if p["id"] == oil["id"] and s["id"] == "SUP-ALNOOR":
                agreed = 1800.0
                last = 1950.0
                history = [1750, 1780, 1800, 1950]
            writes.append((
                "supplier_items",
                f"{s['id']}_{p['id']}",
                {
                    "supplier_id": s["id"],
                    "product_id": p["id"],
                    "agreed_price": agreed,
                    "last_price": last,
                    "price_history": history,
                    "is_demo": True,
                    "store_id": STORE_ID,
                },
            ))
    batch_set(writes)

    # Sales: 90 days for first 25 SKUs (incl. oil), 28 days for the rest
    writes = []
    for idx, p in enumerate(products):
        days = 90 if idx < 25 or p["sku"] == "OIL-5L" else 28
        base_vel = 9.0 if p["sku"] == "OIL-5L" else (2.0 + (hash(p["id"]) % 50) / 20.0)
        for d in range(days):
            day = today - timedelta(days=(days - 1) - d)
            dow = day.weekday()
            factor = 1.35 if dow >= 4 else (0.85 if dow == 0 else 1.0)
            qty = max(0, round(base_vel * factor + math.sin(d / 7) * 0.5, 1))
            rev = round(qty * float(p["list_price"]) * 0.92, 2)
            writes.append((
                "sales_daily",
                f"{p['id']}_{day.isoformat()}",
                {
                    "product_id": p["id"],
                    "date": day.isoformat(),
                    "qty": qty,
                    "revenue": rev,
                    "is_demo": True,
                    "store_id": STORE_ID,
                },
            ))
    batch_set(writes)

    # Stock — cooking oil ~2 days cover (18 units, ~9/day)
    writes = []
    for p in products:
        if p["sku"] == "OIL-5L":
            qty = 18
        elif p["category"] in ("dairy", "bakery"):
            qty = 25 + (hash(p["id"]) % 20)
        else:
            qty = 40 + (hash(p["id"]) % 80)
        expiry = (today + timedelta(days=min(60, int(p["shelf_life_days"] * 0.3)))).isoformat()
        writes.append((
            "stock_batches",
            f"BATCH-SEED-{p['id']}",
            {
                "product_id": p["id"],
                "qty": qty,
                "expiry_date": expiry,
                "received_at": (today - timedelta(days=10)).isoformat(),
                "po_id": "PO-SEED-INIT",
                "is_demo": True,
                "store_id": STORE_ID,
            },
        ))
    batch_set(writes)

    # Open PO for cooking oil scenario (sent, awaiting delivery)
    po_id = "PO-DEMO-OIL-001"
    set_doc(
        "purchase_orders",
        po_id,
        {
            "supplier_id": "SUP-ALNOOR",
            "supplier_name": "Al-Noor Traders",
            "status": "sent",
            "lines": [
                {
                    "product_id": oil["id"],
                    "sku": oil["sku"],
                    "name": oil["name"],
                    "qty": 60,
                    "unit_price": 1800,
                    "line_total": 108000,
                },
                {
                    "product_id": rice["id"],
                    "sku": rice["sku"],
                    "name": rice["name"],
                    "qty": 20,
                    "unit_price": 1450,
                    "line_total": 29000,
                },
                {
                    "product_id": sugar["id"],
                    "sku": sugar["sku"],
                    "name": sugar["name"],
                    "qty": 40,
                    "unit_price": 180,
                    "line_total": 7200,
                },
            ],
            "totals": 144200,
            "currency": "PKR",
            "created_by_agent": "replenishment",
            "approved_by": "manager",
            "reasoning": [
                "Cooking oil 5L: 18 units left, sells about 9 per day, supplier lead time 2 days. Order 60 to cover 7 days after delivery."
            ],
            "is_demo": True,
            "store_id": STORE_ID,
            "created_at": utcnow().isoformat(),
            "planted_scenario": True,
        },
        merge=False,
    )

    # Planted invoice extraction (exact exceptions)
    inv_id = "INV-DEMO-PLANTED"
    planted_extracted = {
        "supplier": "Al-Noor Traders",
        "invoice_number": "AN-2026-8841",
        "date": today.isoformat(),
        "lines": [
            {
                "product_id": oil["id"],
                "sku": oil["sku"],
                "name": oil["name"],
                "qty": 60,
                "unit_price": 1950,  # PRICE_MISMATCH / PRICE_INCREASE vs 1800
                "line_total": 117000,
                "confidence": 0.94,
            },
            {
                "product_id": rice["id"],
                "sku": rice["sku"],
                "name": rice["name"],
                "qty": 18,  # SHORT_DELIVERY by 2
                "unit_price": 1450,
                "line_total": 26100,
                "confidence": 0.91,
            },
            {
                "product_id": sugar["id"],
                "sku": sugar["sku"],
                "name": sugar["name"],
                "qty": 40,
                "unit_price": 180,
                "line_total": 8000,  # ARITHMETIC_ERROR: 40*180=7200
                "confidence": 0.88,
            },
        ],
        "tax": 0,
        "grand_total": 151100,
        "confidence": 0.9,
    }
    set_doc(
        "invoices",
        inv_id,
        {
            "image_url": "/demo/invoice-clean.svg",
            "extracted_json": planted_extracted,
            "confidence": 0.9,
            "match_result": None,
            "status": "uploaded",
            "po_id": po_id,
            "is_demo": True,
            "store_id": STORE_ID,
            "planted_scenario": True,
        },
        merge=False,
    )

    # Sample open payables
    set_doc(
        "payables",
        "PAY-OPEN-001",
        {
            "supplier_id": "SUP-KARACHI",
            "invoice_id": "INV-OLD-001",
            "amount": 48500,
            "due_date": (today + timedelta(days=3)).isoformat(),
            "status": "open",
            "currency": "PKR",
            "is_demo": True,
            "store_id": STORE_ID,
        },
        merge=True,
    )
    set_doc(
        "payables",
        "PAY-OVERDUE-001",
        {
            "supplier_id": "SUP-FAISAL",
            "invoice_id": "INV-OLD-002",
            "amount": 22100,
            "due_date": (today - timedelta(days=5)).isoformat(),
            "status": "open",
            "currency": "PKR",
            "is_demo": True,
            "store_id": STORE_ID,
        },
        merge=True,
    )

    set_doc(
        "meta",
        "seed",
        {
            "seeded_at": utcnow().isoformat(),
            "products": len(products),
            "suppliers": len(SUPPLIERS),
            "planted_po": po_id,
            "planted_invoice": inv_id,
            "store_id": STORE_ID,
            "is_demo": True,
        },
        merge=False,
    )

    return {
        "ok": True,
        "products": len(products),
        "suppliers": len(SUPPLIERS),
        "planted_po": po_id,
        "planted_invoice": inv_id,
        "oil_product_id": oil["id"],
        "oil_seed_qty": 18,
        "reset": reset_counts,
        "is_demo": True,
    }


if __name__ == "__main__":
    print(seed())
