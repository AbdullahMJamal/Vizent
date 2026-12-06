"""Multi-agent orchestrator: Gemini tool-calling when keyed; otherwise specialist tool chain + polish."""

from __future__ import annotations

import logging
import os
import re
from typing import Any

from app.agents.gemini import polish_answer
from app.agents.tool_registry import decls_for_gemini, run_tool, summarize_tool_result
from app.core.audit import log_agent_run
from app.core.config import get_settings

logger = logging.getLogger(__name__)

SYSTEM = """You are VIZENT, an agent-powered operations co-pilot for Pakistani supermarket managers.
You understand English, Urdu (نستعلیق), and Roman Urdu (e.g. "kitna maal khatam", "humein dena hai", "oil compare karo").
You have specialist tools: inventory, search, replenishment, suppliers, payables, invoice exceptions, verifier.
Rules:
1) ALWAYS call tools for facts — never invent stock, prices, PO numbers, amounts, or supplier names.
2) If a tool returns empty / no rows for this store, say the store has no records yet. Do NOT invent demo Gulberg data.
3) For sending orders or recording payments: use request_* tools (approval cards). Never claim you already sent/paid.
4) Answer ANY store ops question helpfully. If tools don't cover it, say what you can do (Approvals / Stock / Orders / Money / Receiving).
5) Reply language is set by the REPLY LANGUAGE line below (UI toggle) — not by whether the user typed Roman Urdu.
6) Keep answers short, concrete, actionable. No code or JSON in the user-facing answer. Light **bold** is OK.
7) Prefer search_products when the user names a product (oil, dahi, chawal, tea…).
8) Only cite IDs that appear in tool results for the signed-in store.
"""


def _system_for_store(
    *,
    store_name: str | None,
    store_id: str | None,
    workspace: str | None,
    locale: str = "en",
) -> str:
    bits = [SYSTEM]
    if store_id or store_name:
        bits.append(
            f"Signed-in store: name={store_name or store_id}, id={store_id or 'unknown'}, "
            f"workspace={workspace or 'store'}. Answer only about this store."
        )
    if _want_urdu("", locale):
        bits.append(
            "REPLY LANGUAGE: Urdu in Nastaliq (Arabic) script. Do not answer in English or Roman Urdu."
        )
    else:
        bits.append(
            "REPLY LANGUAGE: Clear professional English only. "
            "Do not answer in Roman Urdu even if the manager's message is Roman Urdu."
        )
    return "\n".join(bits)


def _want_urdu(_text: str, locale: str) -> bool:
    """Reply language follows the UI locale toggle only (EN vs اردو)."""
    return (locale or "en").lower().startswith("ur")


def _gemini_client():
    key = os.getenv("GEMINI_API_KEY") or get_settings().gemini_api_key
    if not key or key in ("REPLACE_ME", ""):
        return None
    try:
        from google import genai

        return genai.Client(api_key=key)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gemini unavailable: %s", exc)
        return None


def _agentic_gemini(
    message: str,
    *,
    locale: str,
    history: list[dict[str, str]] | None,
    store_name: str | None = None,
    store_id: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any] | None:
    client = _gemini_client()
    if client is None:
        return None

    from google.genai import types

    settings = get_settings()
    tools = types.Tool(function_declarations=[types.FunctionDeclaration(**d) for d in decls_for_gemini()])
    config = types.GenerateContentConfig(
        system_instruction=_system_for_store(
            store_name=store_name, store_id=store_id, workspace=workspace, locale=locale
        ),
        tools=[tools],
        temperature=0.25,
    )

    contents: list[Any] = []
    for h in (history or [])[-8:]:
        role = "user" if h.get("role") == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part(text=h.get("content", ""))]))
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))

    approvals: list[dict[str, Any]] = []
    citations: list[str] = []
    used_tools: list[str] = []

    try:
        for _ in range(6):
            resp = client.models.generate_content(
                model=settings.gemini_model_fast,
                contents=contents,
                config=config,
            )
            candidate = resp.candidates[0] if resp.candidates else None
            if not candidate or not candidate.content:
                break
            parts = candidate.content.parts or []
            fn_calls = [p for p in parts if getattr(p, "function_call", None)]
            if not fn_calls:
                text = getattr(resp, "text", None) or ""
                return {
                    "answer": text.strip()
                    or (
                        "Maine data check kiya — Approvals ya Stock screen dekho, ya dobara poochho."
                        if _want_urdu(message, locale)
                        else "I checked what I could. Try Approvals, or ask another way."
                    ),
                    "citations": citations,
                    "approval": approvals[0] if approvals else None,
                    "approvals": approvals,
                    "suggestions": [],
                    "intent": "agentic",
                    "locale": "ur" if _want_urdu(message, locale) else "en",
                    "agents_used": ["orchestrator", *used_tools],
                    "mode": "gemini_tools",
                }

            contents.append(candidate.content)
            fn_response_parts = []
            for p in fn_calls:
                fc = p.function_call
                name = fc.name
                args = dict(fc.args or {})
                used_tools.append(name)
                result = run_tool(name, args)
                if result.get("approval"):
                    approvals.append(result["approval"])
                raw = result.get("result")
                if isinstance(raw, list):
                    for row in raw[:5]:
                        if isinstance(row, dict):
                            citations.append(
                                str(row.get("id") or row.get("sku") or row.get("supplier") or row.get("name") or "")
                            )
                elif isinstance(raw, dict) and raw.get("id"):
                    citations.append(str(raw["id"]))
                citations = [c for c in citations if c][:8]
                fn_response_parts.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=name,
                            response={"result": summarize_tool_result(name, result)},
                        )
                    )
                )
            contents.append(types.Content(role="user", parts=fn_response_parts))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Agentic Gemini failed: %s", exc)
        return None

    return None


def _plan_tools(message: str) -> list[tuple[str, dict[str, Any]]]:
    lower = message.lower()
    plan: list[tuple[str, dict[str, Any]]] = []

    wants_order = bool(re.search(r"order|آرڈر|manga|draft|restock|po\b| خرید|bhejo|whatsapp|mangwa", lower))
    wants_pay = bool(re.search(r"pay|payable|owe|dena|ادا|قرض|due|money|payment|adaigi", lower))
    wants_stock = bool(re.search(r"low|khatam|stock|maal|کم|ختم|inventory|shelf|cover|kitna", lower))
    wants_supplier = bool(re.search(r"supplier|سپلائر|compare|مووازنہ|vendor|sasta|mehnga", lower))
    wants_health = bool(
        re.search(r"health|tower|status|آج|priority|today|salam|hello|hi\b|assalam|overview|summary", lower)
    )
    wants_invoice = bool(re.search(r"invoice|exception|mismatch|verify|verifier|انوائس", lower))
    wants_ledger = bool(re.search(r"ledger|saved|saving|caught|value|bachat|بچت", lower))
    wants_claim = bool(re.search(r"claim|credit.?note|کلیم", lower))

    # product name search for open asks
    productish = re.search(
        r"\b(oil|teli|teel|dahi|yogurt|yoghurt|chawal|rice|atta|flour|chini|sugar|chai|tea|milk|doodh|"
        r"soap|detergent|ghee|anda|egg|bread|dal)\b",
        lower,
    )

    if wants_health or (
        not any(
            [wants_order, wants_pay, wants_stock, wants_supplier, wants_invoice, wants_ledger, wants_claim, productish]
        )
    ):
        plan.append(("get_business_health", {}))
    if productish:
        plan.append(("search_products", {"query": productish.group(1)}))
    if wants_stock or wants_order:
        plan.append(("get_low_stock", {}))
    if wants_order:
        plan.append(("draft_replenishment_pos", {}))
    if wants_pay:
        plan.append(("list_payables", {}))
    if wants_supplier:
        plan.append(("list_suppliers", {}))
        if productish and productish.group(1) in ("oil", "teli", "teel"):
            plan.append(("compare_oil_suppliers", {}))
        elif "oil" in lower or "teli" in lower:
            plan.append(("compare_oil_suppliers", {}))
        else:
            # Generic supplier ask — list only; compare needs a product_id from search
            pass
    if wants_invoice:
        plan.append(("list_exceptions", {}))
        plan.append(("run_verifier", {}))
    if wants_ledger:
        plan.append(("get_value_ledger", {}))
    if wants_claim:
        plan.append(("list_claims", {}))

    seen: set[str] = set()
    out: list[tuple[str, dict[str, Any]]] = []
    for name, args in plan:
        key = name + str(sorted(args.items()))
        if key in seen:
            continue
        seen.add(key)
        out.append((name, args))
    return out[:6]


def _format_specialist_answer(
    message: str,
    locale: str,
    tool_results: list[tuple[str, dict[str, Any]]],
    history: list[dict[str, str]] | None,
) -> dict[str, Any]:
    ur = _want_urdu(message, locale)
    citations: list[str] = []
    approval = None
    suggestions: list[str] = []
    agents_used = ["orchestrator"]
    fact_bits: list[str] = []
    sections: list[str] = []

    for name, payload in tool_results:
        agents_used.append(name)
        if payload.get("approval") and not approval:
            approval = payload["approval"]
        raw = payload.get("result")
        fact_bits.append(f"{name}: {summarize_tool_result(name, payload)[:1200]}")

        if name == "get_business_health" and isinstance(raw, dict):
            sections.append(
                f"Aaj: stock Rs {raw.get('stock_value', 0):,.0f}, low stock {raw.get('stockout_risk')}, "
                f"open orders {raw.get('open_pos')}, overdue {raw.get('overdue_payables')}."
                if ur
                else (
                    f"Today: stock value Rs {raw.get('stock_value', 0):,.0f}, "
                    f"{raw.get('stockout_risk')} near stockout, {raw.get('open_pos')} open POs, "
                    f"{raw.get('overdue_payables')} overdue payables."
                )
            )
        elif name in ("get_low_stock", "search_products") and isinstance(raw, list):
            bits = [
                f"• {i.get('name')}: {i.get('stock_qty')} left (~{i.get('days_of_cover')}d)"
                for i in raw[:6]
            ]
            citations.extend([str(i.get("sku") or i.get("id")) for i in raw[:6]])
            label = "Kam stock / results:\n" if ur else "Results:\n"
            sections.append(label + ("\n".join(bits) or "None"))
            suggestions.append("Draft restock order")
        elif name == "draft_replenishment_pos":
            if isinstance(raw, dict):
                drafts = raw.get("drafts") if isinstance(raw.get("drafts"), list) else []
                empty_hint = raw.get("hint")
            elif isinstance(raw, list):
                drafts = raw
                empty_hint = None
            else:
                drafts = []
                empty_hint = None
            if drafts and isinstance(drafts[0], dict):
                d = drafts[0]
                po_id = d.get("id")
                citations.append(str(po_id or ""))
                sections.append(
                    f"Draft PO {po_id} for {d.get('supplier_name')} — Rs {d.get('totals')}. "
                    + ("Approve ke baad WhatsApp ready hoga." if ur else "Approve to prepare WhatsApp.")
                )
                req = run_tool("request_approve_po", {"po_id": po_id})
                agents_used.append("request_approve_po")
                if req.get("approval"):
                    approval = req["approval"]
            else:
                sections.append(
                    str(empty_hint)
                    if empty_hint
                    else ("Abhi restock draft ki zaroorat nahi." if ur else "No restock draft needed right now.")
                )
                suggestions.append("Add supplier")
                suggestions.append("Create manual order")
        elif name == "list_payables" and isinstance(raw, list):
            bits = [
                f"• {p.get('supplier_id')}: Rs {p.get('amount')} due {p.get('due_date')}"
                + (" OVERDUE" if p.get("overdue") else "")
                for p in raw[:8]
            ]
            citations.extend([str(p.get("id")) for p in raw[:8]])
            sections.append(("Adaigiyan:\n" if ur else "Payables:\n") + ("\n".join(bits) or "None open"))
            overdue = next((p for p in raw if p.get("overdue")), None)
            if overdue:
                req = run_tool("request_record_payment", {"payable_id": overdue["id"]})
                agents_used.append("request_record_payment")
                if req.get("approval") and not approval:
                    approval = req["approval"]
                    sections.append(
                        "Sab se overdue ke liye approval card tayyar hai — confirm ke baghair payment nahi hogi."
                        if ur
                        else "I prepared an approval card for the most overdue payment — nothing is paid until you confirm."
                    )
            suggestions.append("Open Approvals")
        elif name in ("compare_oil_suppliers", "compare_suppliers_for_product"):
            rows = raw if isinstance(raw, list) else (raw.get("rows") if isinstance(raw, dict) else [])
            hint = raw.get("hint") if isinstance(raw, dict) else None
            if rows:
                bits = [
                    f"• {r.get('supplier')}: Rs {r.get('agreed_price')} · {r.get('lead_time_days')}d · rel {r.get('reliability')}"
                    for r in rows[:5]
                ]
                citations.extend([str(r.get("supplier")) for r in rows[:5]])
                sections.append(("Supplier compare:\n" if ur else "Supplier compare:\n") + "\n".join(bits))
            else:
                sections.append(
                    str(hint)
                    if hint
                    else (
                        "Is product ke liye supplier prices nahi mile — Orders pe supplier add karke order banayein."
                        if ur
                        else "No supplier prices for that product — add a supplier and create an order on Orders."
                    )
                )
                suggestions.append("Open Orders")
                suggestions.append("Add supplier")
        elif name == "list_suppliers" and isinstance(raw, list):
            if not raw:
                sections.append(
                    "Abhi koi supplier nahi — Orders pe Add supplier use karein."
                    if ur
                    else "No suppliers yet — open Orders and add a supplier."
                )
                suggestions.append("Open Orders")
            else:
                bits = [f"• {s.get('name')} ({s.get('lead_time_days')}d) {s.get('phone') or ''}" for s in raw[:8]]
                sections.append(("Suppliers:\n") + "\n".join(bits))
                suggestions.append("Create order")
                suggestions.append("Contact supplier")
        elif name == "list_exceptions" and isinstance(raw, list):
            bits = [f"• {e.get('id')}: {e.get('title') or e.get('type') or e.get('status')}" for e in raw[:6]]
            citations.extend([str(e.get("id")) for e in raw[:6]])
            sections.append(("Open exceptions:\n") + ("\n".join(bits) or "None"))
        elif name == "run_verifier":
            sections.append("Verifier chal gaya — Exceptions check karo." if ur else "Verifier ran — check exceptions.")
        elif name == "get_value_ledger" and isinstance(raw, dict):
            sections.append(
                f"Value Ledger: Rs {raw.get('total_pkr_caught', 0):,.0f} caught. "
                f"Stockouts acted: {raw.get('stockouts_acted')}. "
                + (raw.get("assumptions") or {}).get("label", "")
            )
            citations.extend(
                [str((e.get("source_refs") or {}).get("invoice_id") or e.get("id")) for e in (raw.get("entries") or [])[:5]]
            )
            suggestions.append("Open Value Ledger")
        elif name == "list_claims" and isinstance(raw, list):
            bits = [f"• {c.get('id')}: Rs {c.get('amount')} ({c.get('status')})" for c in raw[:6]]
            sections.append(("Claims:\n") + ("\n".join(bits) or "None"))
            citations.extend([str(c.get("id")) for c in raw[:6]])

    if not sections:
        from app.core.store_ctx import current_workspace

        if current_workspace() != "demo":
            sections.append(
                "Is store mein abhi records nahi mile. Orders pe supplier add karke draft PO banayein, "
                "phir Receiving pe invoice upload karein. Demo chahiye ho to Sign out → View demo store."
                if ur
                else "This store has no records yet. Open Orders to add a supplier and create a draft PO, "
                "then upload the invoice under Receiving. For the Gulberg sample, sign out → View demo store."
            )
            suggestions = ["Open Orders", "Add supplier", "Open Receiving"]
        else:
            sections.append(
                "Main stock, order, adaigi, supplier compare, aur invoice issues mein madad kar sakta hoon. "
                "Order bhejne ya payment se pehle aap ki ijazat loonga."
                if ur
                else "I can help with stock, orders, payables, supplier choice, and invoice issues. "
                "I’ll ask your permission before sending orders or recording payments."
            )
            suggestions = ["What’s running low?", "Draft restock order", "Who do we owe?", "Business health"]

    raw_answer = "\n\n".join(sections)
    polished = polish_answer(
        user_message=message,
        facts="\n".join(fact_bits)[:5000],
        want_urdu=ur,
        history=history,
    )
    answer = polished or raw_answer

    if approval:
        suggestions = ["Open Approvals", *suggestions]
    seen_s: set[str] = set()
    uniq_s: list[str] = []
    for s in suggestions:
        if s in seen_s:
            continue
        seen_s.add(s)
        uniq_s.append(s)

    return {
        "answer": answer,
        "citations": [c for c in citations if c][:10],
        "approval": approval,
        "suggestions": uniq_s[:4],
        "intent": "specialist_chain",
        "locale": "ur" if ur else "en",
        "agents_used": agents_used,
        "mode": "multi_agent_tools" + ("+gemini_polish" if polished else ""),
    }


def _fallback_specialists(
    message: str, locale: str, history: list[dict[str, str]] | None
) -> dict[str, Any]:
    plan = _plan_tools(message)
    results: list[tuple[str, dict[str, Any]]] = []
    for name, args in plan:
        results.append((name, run_tool(name, args)))
    return _format_specialist_answer(message, locale, results, history)


def handle_message(
    message: str,
    locale: str = "en",
    history: list[dict[str, str]] | None = None,
    store_name: str | None = None,
    store_id: str | None = None,
    workspace: str | None = None,
) -> dict[str, Any]:
    text = (message or "").strip()
    if not text:
        return {
            "answer": "Ask me about stock, orders, payables, or today’s priorities.",
            "citations": [],
            "approval": None,
            "suggestions": ["What’s running low?", "Who do we owe?"],
            "agents_used": ["orchestrator"],
            "mode": "empty",
        }

    agentic = _agentic_gemini(
        text,
        locale=locale,
        history=history,
        store_name=store_name,
        store_id=store_id,
        workspace=workspace,
    )
    result = agentic or _fallback_specialists(text, locale, history)

    log_agent_run(
        agent="orchestrator",
        action="chat",
        inputs={"message": text, "locale": locale, "mode": result.get("mode")},
        outputs={
            "agents_used": result.get("agents_used"),
            "has_approval": bool(result.get("approval")),
        },
        reason="Multi-agent store assistance",
    )
    return result
