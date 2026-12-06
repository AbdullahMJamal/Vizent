from app.tools.forecast import days_of_cover, moving_average_with_dow, suggested_order_qty
from app.tools.matching import line_arithmetic_ok, match_invoice_to_po


def test_moving_average_basic():
    sales = [{"date": f"2026-01-{d:02d}", "qty": 10} for d in range(1, 29)]
    fc = moving_average_with_dow(sales, window_days=28, as_of=__import__("datetime").date(2026, 1, 28))
    assert fc["avg_daily"] == 10
    assert fc["forecast_daily"] > 0


def test_days_of_cover():
    assert days_of_cover(18, 9) == 2.0
    assert days_of_cover(0, 9) == 0.0


def test_suggested_order_qty_pack():
    qty = suggested_order_qty(stock_qty=18, forecast_daily=9, lead_time_days=2, cover_days=7, pack_size=12)
    assert qty % 12 == 0
    assert qty >= 60


def test_arithmetic():
    assert line_arithmetic_ok(40, 180, 7200)
    assert not line_arithmetic_ok(40, 180, 8000)


def test_planted_exceptions():
    po = {
        "id": "PO-1",
        "lines": [
            {"product_id": "PRD-001", "qty": 60, "unit_price": 1800},
            {"product_id": "PRD-002", "qty": 20, "unit_price": 1450},
            {"product_id": "PRD-003", "qty": 40, "unit_price": 180},
        ],
    }
    extracted = {
        "invoice_number": "AN-1",
        "lines": [
            {"product_id": "PRD-001", "qty": 60, "unit_price": 1950, "line_total": 117000, "confidence": 0.9},
            {"product_id": "PRD-002", "qty": 18, "unit_price": 1450, "line_total": 26100, "confidence": 0.9},
            {"product_id": "PRD-003", "qty": 40, "unit_price": 180, "line_total": 8000, "confidence": 0.9},
        ],
        "tax": 0,
        "grand_total": 151100,
    }
    supplier_items = [{"product_id": "PRD-001", "agreed_price": 1800}]
    result = match_invoice_to_po(extracted=extracted, po=po, supplier_items=supplier_items)
    types = {e["type"] for e in result["exceptions"]}
    assert "PRICE_MISMATCH" in types or "PRICE_INCREASE" in types
    assert "SHORT_DELIVERY" in types
    assert "ARITHMETIC_ERROR" in types


def test_match_by_product_name():
    """Vision often returns names only — must bind to PO product_id."""
    from app.tools.matching import resolve_invoice_lines_to_po

    po_lines = [
        {"product_id": "PRD-OIL", "sku": "OIL-5L", "name": "Cooking Oil 5L", "qty": 12, "unit_price": 2500},
    ]
    extracted_lines = [
        {"name": "Cooking Oil 5L", "qty": 12, "unit_price": 2600, "line_total": 31200, "confidence": 0.85},
    ]
    resolved = resolve_invoice_lines_to_po(extracted_lines, po_lines)
    assert resolved[0]["product_id"] == "PRD-OIL"

    result = match_invoice_to_po(
        extracted={"invoice_number": "X-1", "lines": extracted_lines, "tax": 0, "grand_total": 31200},
        po={"id": "PO-X", "lines": po_lines},
        supplier_items=[{"product_id": "PRD-OIL", "agreed_price": 2500}],
    )
    assert result["resolved_lines"][0]["product_id"] == "PRD-OIL"
    types = {e["type"] for e in result["exceptions"]}
    assert "PRICE_MISMATCH" in types or "PRICE_INCREASE" in types
    assert "UNMATCHED_LINE" not in types
