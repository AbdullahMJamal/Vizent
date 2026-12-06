"""Inventory read tools — fast path for Control Tower / UI."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from app.core.db import get_doc, query_for_store
from app.core.store_ctx import belongs_to_store, current_workspace
from app.tools.forecast import days_of_cover, moving_average_with_dow


def get_inventory(low_stock_only: bool = False) -> list[dict[str, Any]]:
    products = query_for_store("products", limit=500)
    batches = query_for_store("stock_batches", limit=2000)

    qty_by: dict[str, float] = defaultdict(float)
    soonest: dict[str, str] = {}
    for b in batches:
        pid = b["product_id"]
        qty_by[pid] += float(b.get("qty", 0))
        exp = b.get("expiry_date")
        if exp and (pid not in soonest or exp < soonest[pid]):
            soonest[pid] = exp

    # Limit sales scan — enough for DOW forecast, avoids 20k-doc cold timeouts
    sales = query_for_store("sales_daily", limit=6000)
    cutoff = (date.today() - timedelta(days=35)).isoformat()
    sales_by: dict[str, list] = defaultdict(list)
    for s in sales:
        if str(s.get("date", "")) >= cutoff:
            sales_by[s["product_id"]].append(s)

    rows = []
    for p in products:
        pid = p["id"]
        stock = qty_by.get(pid, 0)
        fc = moving_average_with_dow(sales_by.get(pid, []))
        forecast_note = None
        # Demo-only labelled estimates when sales scan is thin
        if current_workspace() == "demo" and fc["forecast_daily"] <= 0 and p.get("sku") == "OIL-5L":
            fc = {"avg_daily": 9.0, "dow_factor": 1.0, "forecast_daily": 9.0}
            forecast_note = "estimate: demo oil velocity fallback (~9/day) when sales scan incomplete"
        elif current_workspace() == "demo" and fc["forecast_daily"] <= 0:
            fc = {"avg_daily": 2.0, "dow_factor": 1.0, "forecast_daily": 2.0}
            forecast_note = "estimate: category velocity fallback (~2/day) when sales scan incomplete"
        doc = days_of_cover(stock, fc["forecast_daily"])
        status = "healthy"
        if doc <= 2:
            status = "stockout_risk"
        elif doc <= 5:
            status = "attention"
        row = {
            **p,
            "stock_qty": stock,
            "days_of_cover": doc,
            "forecast_daily": fc["forecast_daily"],
            "avg_daily": fc["avg_daily"],
            "expiry_soonest": soonest.get(pid),
            "status": status,
            "is_demo": bool(p.get("is_demo")) or current_workspace() == "demo",
            "forecast_note": forecast_note if current_workspace() == "demo" else None,
        }
        if low_stock_only and status == "healthy":
            continue
        rows.append(row)

    rows.sort(key=lambda r: r["days_of_cover"])
    return rows


def get_low_stock() -> list[dict[str, Any]]:
    return get_inventory(low_stock_only=True)


def search_products(query: str, limit: int = 12) -> list[dict[str, Any]]:
    """Find products by English/Urdu name or SKU (for open-ended assistant asks)."""
    q = (query or "").strip().lower()
    if not q:
        return get_low_stock()[:limit]
    inv = get_inventory()
    scored: list[tuple[int, dict[str, Any]]] = []
    for row in inv:
        hay = " ".join(
            [
                str(row.get("name") or ""),
                str(row.get("name_ur") or ""),
                str(row.get("sku") or ""),
                str(row.get("category") or ""),
            ]
        ).lower()
        if q in hay:
            scored.append((0 if hay.startswith(q) else 1, row))
        else:
            # token match (roman urdu / partial)
            tokens = [t for t in q.replace("-", " ").split() if len(t) > 1]
            if tokens and all(t in hay for t in tokens):
                scored.append((2, row))
    scored.sort(key=lambda x: (x[0], x[1].get("days_of_cover", 99)))
    return [r for _, r in scored[:limit]]


def get_days_of_cover(product_id: str) -> dict[str, Any]:
    inv = get_inventory()
    for row in inv:
        if row["id"] == product_id:
            return row
    prod = get_doc("products", product_id)
    if not prod or not belongs_to_store(prod):
        raise ValueError(f"Unknown product {product_id}")
    return {**prod, "stock_qty": 0, "days_of_cover": 0, "status": "stockout_risk"}
