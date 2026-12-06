"""Optional Gemini helper — never does arithmetic or DB writes."""

from __future__ import annotations

import logging
import os
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)


def _client():
    key = os.getenv("GEMINI_API_KEY") or get_settings().gemini_api_key
    if not key or key in ("REPLACE_ME",):
        return None
    try:
        from google import genai

        return genai.Client(api_key=key)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gemini client unavailable: %s", exc)
        return None


def polish_answer(
    *,
    user_message: str,
    facts: str,
    want_urdu: bool,
    history: list[dict[str, str]] | None = None,
) -> str | None:
    """Turn structured tool facts into a natural bilingual store-manager reply."""
    client = _client()
    if client is None:
        return None
    settings = get_settings()
    if want_urdu:
        lang_block = (
            "REQUIRED LANGUAGE: Urdu in Nastaliq (Arabic script), e.g. آج تیل کا اسٹاک کم ہے۔\n"
            "Forbidden: English sentences, Roman Urdu (kitna/hai/yeh)."
        )
    else:
        lang_block = (
            "REQUIRED LANGUAGE: Clear professional English only.\n"
            "Forbidden: Roman Urdu (no 'yeh hai', 'kitna', 'aur', 'din ka cover' as the main sentence style). "
            "Translate tool facts into English (e.g. '18 bottles left, ~1.5 days of cover')."
        )
    hist = ""
    for h in (history or [])[-6:]:
        hist += f"{h.get('role','user')}: {h.get('content','')}\n"
    prompt = f"""You are VIZENT, an operations assistant for a Pakistani supermarket manager.
{lang_block}
Be warm, concrete, and actionable. Do NOT invent numbers.
Use ONLY these verified facts from the system tools:

{facts}

Recent chat:
{hist}

Manager said: {user_message}

Rules:
- Never invent stock, prices, or PO numbers.
- If an approval is needed, say they must tap Approve in the app.
- Keep under 120 words. No code, no JSON, no markdown fences.
- Light emphasis with **bold** on product/PO names is OK; the app will render it.
"""
    try:
        res = client.models.generate_content(model=settings.gemini_model_fast, contents=prompt)
        text = getattr(res, "text", None) or ""
        return text.strip() or None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Gemini polish failed: %s", exc)
        return None
