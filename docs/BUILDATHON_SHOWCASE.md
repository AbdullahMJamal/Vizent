# VIZENT — Buildathon showcase

**See clearly. Operate intelligently.**

Judges-ready ~3 minute walkthrough + 30s elevator cut.  
Live: https://vizent-web-welcz4gtxq-el.a.run.app  
Login: `manager@vizent.store` / `Vizent@2026` (or **View demo store**)

Artifacts:

| File | Purpose |
| --- | --- |
| [showcase/vizent-buildathon-vo.mp3](showcase/vizent-buildathon-vo.mp3) | Full voiceover (~3 min) |
| [showcase/vizent-elevator-vo.mp3](showcase/vizent-elevator-vo.mp3) | 30s pitch VO |
| [showcase/vizent-buildathon-walkthrough.mp4](showcase/vizent-buildathon-walkthrough.mp4) | 16:9 montage + full VO |
| [showcase/vizent-elevator.mp4](showcase/vizent-elevator.mp4) | 16:9 short cut |
| [showcase/script_full.txt](showcase/script_full.txt) | Plain TTS script |
| [showcase/script_elevator.txt](showcase/script_elevator.txt) | Elevator TTS script |

## What is real vs demo (say this to judges)

- **Real:** Cloud Run, Firestore, Gemini chat/tools/vision, deterministic invoice↔PO match, approval gates, WhatsApp `wa.me` links, Value Ledger math in code.
- **Demo data:** Seeded Lahore SKUs, suppliers, planted invoice (labelled). Agents never invent Gulberg numbers on an empty own-store.
- **Not claimed:** Full 15-invoice eval harness and hard org isolation (Roadmap).

## Click agenda (record / capture)

1. Open live URL → **View demo store** or login as manager.
2. **Settings** → **Refresh store data** (oil stockout + planted invoice).
3. **Home** — Today strip: stock value, near stockout, open orders.
4. **Stock** — Cooking Oil 5L ~2 days cover.
5. **Orders** → **Draft replenishment POs** → open draft → **Edit · WhatsApp · send**.
6. **Receiving** → `INV-DEMO-PLANTED` → **Run match** → exceptions → **Draft claim** → approve claim → **Approve corrected receipt**.
7. **Value Ledger** — PKR caught with source IDs.
8. Assistant → **Reply: EN** then ask in Roman Urdu: *Humein kis supplier ko is hafte kitna dena hai?* → show bilingual / agent tools.

---

## Timed voiceover (~1:56 spoken / ~1:56 MP4)

Spoken lines match [showcase/script_full.txt](showcase/script_full.txt). Frame hold ≈10.6s each in the assembled walkthrough.

| Time | Screen / caption | Spoken |
| --- | --- | --- |
| 0:00–0:18 | Login / Home | Pakistani supermarket ops drown in stockouts, messy invoices, and money due on WhatsApp. VIZENT is an agent-powered operations co-pilot. Specialists draft and check. You approve every commit that moves cash or stock. |
| 0:18–0:38 | How it works | Meet the roster. The Orchestrator routes English, Urdu, and Roman Urdu. Invoice, Replenishment, Supplier, Payables, and Verifier agents call typed, audited tools. Large language models never do the arithmetic, and they never write the database alone. |
| 0:38–1:00 | Settings → Stock | Start on the live demo store. Refresh store data so judges see the planted stockout every time. On Stock, Cooking Oil five litre shows roughly two days of cover. Forecast math in code surfaces the risk before shelves go empty. |
| 1:00–1:22 | Orders → Approvals | Open Orders. Draft replenishment purchase orders. Review the draft. Edit quantity. Confirm the WhatsApp number. Approve — and VIZENT opens a ready-to-send WhatsApp link. Human tap required. |
| 1:22–1:42 | Receiving + match | Link the planted invoice. Run match. Deterministic code flags price mismatch, short delivery, and arithmetic errors. Draft a supplier claim, then approve the corrected goods receipt. |
| 1:42–1:52 | Value Ledger | Value Ledger books every rupee caught with source IDs. The amounts come from exception math in code. |
| 1:52–1:56 | Assistant + CTA | Ask in Roman Urdu who you owe this week. Toggle Reply English or Urdu. See clearly. Operate intelligently. Live on Cloud Run — manager at vizent.store. |

### Caption overlays (optional burn-in)

1. `Agents draft. Humans approve.`
2. `Multi-agent · commit-gated`
3. `Stockout risk → draft PO`
4. `WhatsApp send · human tap`
5. `Match · claim · receive`
6. `Value Ledger · PKR in code`
7. `EN · Urdu · Roman Urdu`

---

## 30-second elevator (~26s)

- Script: [showcase/script_elevator.txt](showcase/script_elevator.txt)
- Audio: [showcase/vizent-elevator-vo.mp3](showcase/vizent-elevator-vo.mp3)
- Video: [showcase/vizent-elevator.mp4](showcase/vizent-elevator.mp4) (login/home → how → receiving → ledger → assistant)

Spoken summary: problem → multi-agent + guardrails → WhatsApp + invoice claim + ledger → bilingual ask → CTA.

---

## Rebuild

```bash
# From repo root (venv with edge-tts + imageio-ffmpeg)
./scripts/buildathon_tts.sh
./scripts/buildathon_video.sh
```
