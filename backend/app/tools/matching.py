"""Deterministic invoice ↔ PO matching. LLM extracts; code decides exceptions."""

from __future__ import annotations

import re
from typing import Any


def line_arithmetic_ok(qty: float, unit_price: float, line_total: float, tol: float = 0.05) -> bool:
    expected = round(qty * unit_price, 2)
    return abs(expected - round(line_total, 2)) <= tol


def _norm_token(raw: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(raw or "").lower())


def _line_keys(line: dict[str, Any]) -> list[str]:
    keys: list[str] = []
    for field in ("product_id", "sku", "name", "name_ur"):
        token = _norm_token(line.get(field))
        if token and token not in keys:
            keys.append(token)
    return keys


def resolve_invoice_lines_to_po(
    extracted_lines: list[dict[str, Any]],
    po_lines: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Attach PO product_id/sku/name when vision only returned product names."""
    unused = list(po_lines)
    resolved: list[dict[str, Any]] = []

    for line in extracted_lines:
        match: dict[str, Any] | None = None
        inv_keys = _line_keys(line)

        # Exact product_id / sku / normalized name
        for i, po_line in enumerate(unused):
            po_keys = _line_keys(po_line)
            if inv_keys and any(k in po_keys for k in inv_keys):
                match = po_line
                unused.pop(i)
                break

        # Substring name match (Cooking Oil vs Cooking Oil 5L)
        if match is None:
            inv_name = _norm_token(line.get("name"))
            if inv_name and len(inv_name) >= 3:
                for i, po_line in enumerate(unused):
                    po_name = _norm_token(po_line.get("name"))
                    if po_name and (inv_name in po_name or po_name in inv_name):
                        match = po_line
                        unused.pop(i)
                        break

        enriched = {**line}
        if match:
            enriched["product_id"] = match.get("product_id") or enriched.get("product_id")
            enriched["sku"] = enriched.get("sku") or match.get("sku")
            if not enriched.get("name"):
                enriched["name"] = match.get("name")
            enriched["matched_by"] = "po_line"
        resolved.append(enriched)

    # Single-line invoices: if still unmatched and only one PO line left, bind it
    if len(resolved) == 1 and unused and not resolved[0].get("product_id"):
        only = unused[0]
        resolved[0] = {
            **resolved[0],
            "product_id": only.get("product_id"),
            "sku": resolved[0].get("sku") or only.get("sku"),
            "name": resolved[0].get("name") or only.get("name"),
            "matched_by": "single_line",
        }

    return resolved


def match_invoice_to_po(
    *,
    extracted: dict[str, Any],
    po: dict[str, Any],
    supplier_items: list[dict[str, Any]],
    price_increase_threshold: float = 0.05,
) -> dict[str, Any]:
    """
    Compare extracted invoice lines to PO lines and agreed prices.
    Returns match_result + exceptions list.
    """
    exceptions: list[dict[str, Any]] = []
    po_line_list = list(po.get("lines") or [])
    enriched_lines = resolve_invoice_lines_to_po(list(extracted.get("lines") or []), po_line_list)
    po_lines = {str(l.get("product_id") or l.get("sku")): l for l in po_line_list if l.get("product_id") or l.get("sku")}
    # Also index by normalized name for lookup after resolve
    for l in po_line_list:
        pid = str(l.get("product_id") or "")
        if pid:
            po_lines[pid] = l
    agreed = {(si["product_id"]): float(si.get("agreed_price", 0)) for si in supplier_items}

    matched_lines = []
    for line in enriched_lines:
        pid = str(line.get("product_id") or line.get("sku") or "")
        qty = float(line.get("qty", 0))
        unit_price = float(line.get("unit_price", 0))
        line_total = float(line.get("line_total", qty * unit_price))
        conf = float(line.get("confidence", 0.9))
        label = line.get("name") or pid or "line"

        if conf < 0.6:
            exceptions.append(
                {
                    "type": "LOW_CONFIDENCE_EXTRACTION",
                    "severity": "action_required",
                    "product_id": pid or None,
                    "explanation": f"Low confidence ({conf:.0%}) extracting line for {label}.",
                    "recommended_action": "Review image and correct fields before approving.",
                }
            )

        if not line_arithmetic_ok(qty, unit_price, line_total):
            exceptions.append(
                {
                    "type": "ARITHMETIC_ERROR",
                    "severity": "action_required",
                    "product_id": pid or None,
                    "explanation": (
                        f"Line total {line_total} ≠ {qty} × {unit_price} "
                        f"(= {round(qty * unit_price, 2)})."
                    ),
                    "recommended_action": "Correct line total or unit price, then re-check.",
                }
            )

        po_line = po_lines.get(pid) if pid else None
        if not po_line:
            exceptions.append(
                {
                    "type": "UNMATCHED_LINE",
                    "severity": "action_required",
                    "product_id": pid or None,
                    "explanation": f"Could not match invoice line “{label}” to the linked PO.",
                    "recommended_action": "Load lines from the PO or fix the product name, then re-match.",
                }
            )

        if po_line:
            ordered = float(po_line.get("qty", 0))
            if qty < ordered:
                exceptions.append(
                    {
                        "type": "SHORT_DELIVERY",
                        "severity": "action_required",
                        "product_id": pid,
                        "explanation": f"Ordered {ordered}, invoice shows {qty} (short {ordered - qty}).",
                        "recommended_action": "Confirm short delivery with supplier or adjust receipt.",
                    }
                )
            elif qty > ordered:
                exceptions.append(
                    {
                        "type": "OVER_DELIVERY",
                        "severity": "attention_needed",
                        "product_id": pid,
                        "explanation": f"Ordered {ordered}, invoice shows {qty}.",
                        "recommended_action": "Accept over-delivery or refuse excess.",
                    }
                )

            ordered_price = float(po_line.get("unit_price", agreed.get(pid, 0)))
            if ordered_price and abs(unit_price - ordered_price) > 0.01:
                exceptions.append(
                    {
                        "type": "PRICE_MISMATCH",
                        "severity": "action_required",
                        "product_id": pid,
                        "explanation": f"Invoice price {unit_price} vs PO/agreed {ordered_price}.",
                        "recommended_action": "Approve adjusted price or reject line.",
                    }
                )

        if pid in agreed and agreed[pid] > 0:
            hike = (unit_price - agreed[pid]) / agreed[pid]
            if hike > price_increase_threshold:
                exceptions.append(
                    {
                        "type": "PRICE_INCREASE",
                        "severity": "attention_needed",
                        "product_id": pid,
                        "explanation": f"Price up {hike:.0%} vs agreed {agreed[pid]}.",
                        "recommended_action": "Confirm new price with supplier.",
                    }
                )

        matched_lines.append({**line, "matched_po": bool(po_line)})

    grand = float(extracted.get("grand_total") or 0)
    sum_lines = round(
        sum(
            float(l.get("line_total") or (float(l.get("qty") or 0) * float(l.get("unit_price") or 0)))
            for l in enriched_lines
        ),
        2,
    )
    tax = float(extracted.get("tax") or 0)
    if grand and abs(sum_lines + tax - grand) > 0.5:
        exceptions.append(
            {
                "type": "ARITHMETIC_ERROR",
                "severity": "action_required",
                "product_id": None,
                "explanation": f"Grand total {grand} ≠ lines {sum_lines} + tax {tax}.",
                "recommended_action": "Fix totals before posting payable.",
            }
        )

    status = "clean" if not exceptions else "exceptions"
    return {
        "status": status,
        "matched_lines": matched_lines,
        "exceptions": exceptions,
        "po_id": po.get("id"),
        "invoice_number": extracted.get("invoice_number"),
        "resolved_lines": enriched_lines,
    }
