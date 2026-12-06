"""Deterministic demand forecast — LLM never does this math."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from typing import Any


def moving_average_with_dow(
    sales: list[dict[str, Any]],
    *,
    window_days: int = 28,
    as_of: date | None = None,
) -> dict[str, float]:
    """
    Return forecast metrics for a product from sales_daily rows.
    sales items: {date: 'YYYY-MM-DD', qty: number}
    """
    as_of = as_of or date.today()
    start = as_of - timedelta(days=window_days - 1)
    by_day: dict[date, float] = defaultdict(float)
    for row in sales:
        d = date.fromisoformat(str(row["date"])[:10])
        if start <= d <= as_of:
            by_day[d] += float(row.get("qty", 0))

    if not by_day:
        return {
            "avg_daily": 0.0,
            "dow_factor": 1.0,
            "forecast_daily": 0.0,
            "days_of_cover": 999.0,
        }

    total = sum(by_day.values())
    avg = total / window_days

    # Day-of-week factor for tomorrow
    target_dow = (as_of + timedelta(days=1)).weekday()
    dow_vals = [by_day[d] for d in by_day if d.weekday() == target_dow]
    dow_avg = (sum(dow_vals) / len(dow_vals)) if dow_vals else avg
    factor = (dow_avg / avg) if avg > 0 else 1.0
    forecast = avg * factor
    return {
        "avg_daily": round(avg, 3),
        "dow_factor": round(factor, 3),
        "forecast_daily": round(forecast, 3),
    }


def days_of_cover(stock_qty: float, forecast_daily: float) -> float:
    if forecast_daily <= 0:
        return 999.0 if stock_qty > 0 else 0.0
    return round(stock_qty / forecast_daily, 2)


def suggested_order_qty(
    *,
    stock_qty: float,
    forecast_daily: float,
    lead_time_days: int,
    cover_days: int = 7,
    pack_size: int = 1,
) -> int:
    need = forecast_daily * (lead_time_days + cover_days) - stock_qty
    if need <= 0:
        return 0
    packs = int((need + pack_size - 1) // pack_size)
    return packs * pack_size
