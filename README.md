<p align="center">
  <img src="docs/readme/vizent-hero-banner.jpg" alt="VIZENT — See clearly. Operate intelligently." width="100%" />
</p>

<p align="center">
  <strong>Agent-powered procure-to-pay for Pakistani supermarket operators.</strong><br/>
  Specialists draft and check. Humans approve every commit.
</p>

<p align="center">
  <a href="https://vizent-web-welcz4gtxq-el.a.run.app"><img src="https://img.shields.io/badge/Live-Demo-0F9D9A?style=for-the-badge" alt="Live Demo" /></a>
  <a href="https://vizent-api-welcz4gtxq-el.a.run.app/health"><img src="https://img.shields.io/badge/API-Healthy-22C3E6?style=for-the-badge" alt="API Health" /></a>
  <a href="https://vizent-web-welcz4gtxq-el.a.run.app/watch"><img src="https://img.shields.io/badge/Watch-VO_walkthrough-1B2A4A?style=for-the-badge" alt="VO walkthrough" /></a>
  <img src="https://img.shields.io/badge/Next.js_15-black?style=for-the-badge&logo=nextdotjs" alt="Next.js 15" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/Gemini-4285F4?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini" />
  <img src="https://img.shields.io/badge/Cloud_Run-4285F4?style=for-the-badge&logo=googlecloud&logoColor=white" alt="Cloud Run" />
</p>

<p align="center">
  <a href="https://vizent-web-welcz4gtxq-el.a.run.app"><b>Open live app</b></a>
  ·
  <a href="#watch-vizent">Watch demo</a>
  ·
  <a href="#-3-minute-demo">3-min path</a>
  ·
  <a href="#-product-gallery">Gallery</a>
  ·
  <a href="#-local-setup">Local setup</a>
  ·
  <a href="ARCHITECTURE.md">Architecture</a>
  ·
  <a href="AGENTS.md">Agents</a>
</p>

---

## Watch VIZENT

Showcase walkthrough with burned-in captions (autoplays in the README like the gallery images).  
For voiceover audio, open the [MP4](docs/showcase/vizent-buildathon-walkthrough.mp4).

<p align="center">
  <img src="docs/showcase/vizent-buildathon-walkthrough.gif" alt="VIZENT showcase walkthrough with captions" width="900" />
</p>

<p align="center">
  <a href="docs/showcase/vizent-buildathon-walkthrough.mp4"><b>▶ MP4 with voiceover</b></a>
  ·
  <a href="docs/BUILDATHON_SHOWCASE.md">Script + click agenda</a>
</p>

---

## Why VIZENT

Supermarket ops drown in stockouts, messy supplier invoices, and money due — often while juggling English, Urdu, and Roman Urdu on WhatsApp.

**VIZENT** is a multi-agent operations co-pilot:

| Principle | What it means |
| --- | --- |
| **Agents draft** | Replenishment, invoice extract, claims, payables summaries |
| **Code owns money** | Match, totals, Value Ledger — deterministic Python, never LLM arithmetic |
| **Humans approve** | Send PO, GRN, payment, claim approve — every commit needs a tap |
| **Bilingual by default** | Chat + voice: English · Urdu · Roman Urdu |

---

## Live demo (judges)

| | URL |
| --- | --- |
| **Web** | https://vizent-web-welcz4gtxq-el.a.run.app |
| **API** | https://vizent-api-welcz4gtxq-el.a.run.app |
| **Health** | https://vizent-api-welcz4gtxq-el.a.run.app/health |

**Demo login**

```text
Email:    manager@vizent.store
Password: Vizent@2026
```

Or tap **View demo store** on `/login` for the seeded Gulberg, Lahore walkthrough (no account required).

> Project `gdp-event-p5sm7m` · Region `asia-south1` · Firestore `(default)` · Secret `GEMINI_API_KEY`

<p align="center">
  <img src="docs/readme/01-login.png" alt="VIZENT login — Sign in or View demo store" width="720" />
</p>

---

## Product gallery

### Control Tower home

Demo walkthrough, Today strip (stock value, stockouts, open orders, overdue), and “Do next” inbox.

<p align="center">
  <img src="docs/readme/02-home.png" alt="VIZENT home — Gulberg demo store overview" width="900" />
</p>

<p align="center">
  <img src="docs/readme/02b-home-metrics.png" alt="Today metrics and Do next actions" width="900" />
</p>

### Stock — days of cover

Cooking Oil 5L surfaces near stockout (~1.5 days cover) before shelves go empty.

<p align="center">
  <img src="docs/readme/03-inventory.png" alt="Inventory with days of cover and bilingual product names" width="900" />
</p>

### Approvals — edit · WhatsApp · send

Agents draft the PO with supplier reasoning. You edit qty / phone / message, then approve. Nothing commits until you do.

<p align="center">
  <img src="docs/readme/04-approvals.png" alt="Approvals inbox with draft PO ready for WhatsApp send" width="900" />
</p>

### Receiving — invoice ↔ PO match

Link `INV-DEMO-PLANTED`, run deterministic match, then draft a claim and approve the corrected receipt.

<p align="center">
  <img src="docs/readme/05-receiving.png" alt="Receiving — planted invoice linked to PO" width="900" />
</p>

### Exceptions caught in code

Live match flags **PRICE_MISMATCH**, **PRICE_INCREASE**, **SHORT_DELIVERY**, and **ARITHMETIC_ERROR** — with next-step guidance.

<p align="center">
  <img src="docs/readme/09-invoice-match.png" alt="Invoice match exceptions: price, short delivery, arithmetic" width="900" />
</p>

### Value Ledger

After match → claim → approve: **Rs 12,700** booked (overcharge 9,000 · shortage 2,900 · arithmetic 800). Each row links to source IDs — math is code, not model guessing.

<p align="center">
  <img src="docs/readme/06-value-ledger.png" alt="Value Ledger — Rs 12,700 PKR caught from invoice exceptions" width="900" />
</p>

### Assistant — EN / Urdu / Roman Urdu

Ask: *Humein kis supplier ko is hafte kitna dena hai?* — tools cite live payables (`list_payables`, record IDs).

<p align="center">
  <img src="docs/readme/08-assistant.png" alt="VIZENT assistant answering Roman Urdu payables question" width="900" />
</p>

### How it works

<p align="center">
  <img src="docs/readme/07-how-it-works.png" alt="How VIZENT works — six-step agent + human loop" width="900" />
</p>

---

## 3-minute demo

Prefer video? Play the [captioned VO walkthrough](docs/showcase/vizent-buildathon-walkthrough.mp4) above.

Live click path:

1. **Settings** → **Refresh store data** (resets oil stockout + planted invoice).
2. **Home / Stock** — Cooking Oil 5L ~2 days cover.
3. **Orders / Approvals** → Draft replenishment → **Edit · WhatsApp · send**.
4. **Receiving** → `INV-DEMO-PLANTED` → **Run match** → see PRICE / SHORT / ARITHMETIC → **Draft claim** → Approve claim → **Approve corrected receipt**.
5. **Value Ledger** — PKR caught with source IDs (expected claim total **Rs 12,700** on the planted invoice).
6. **Assistant** (mic or text): *Humein kis supplier ko is hafte kitna dena hai?*

Timed voiceover + rebuild scripts: [docs/BUILDATHON_SHOWCASE.md](docs/BUILDATHON_SHOWCASE.md) · `scripts/buildathon_tts.sh` · `scripts/buildathon_video.sh`

---

## Agent roster

| ID | Agent | Role |
| --- | --- | --- |
| **A1** | Orchestrator | EN / Urdu / Roman Urdu chat + voice routing; merges answers; approval cards |
| **A2** | Invoice | Vision or planted extract + deterministic PO match; approve receipt |
| **A3** | Replenishment | Forecast (code) + draft POs |
| **A4** | Supplier | Compare vendors, WhatsApp drafts, claims |
| **A6** | Payables | Who you owe; pay with approval |
| **A9** | Verifier | Control Tower consistency |
| **A12** | Voice | Browser STT → Orchestrator; TTS optional |

Full tool list and guardrails: [AGENTS.md](AGENTS.md)

---

## Architecture

```text
Browser (Next.js · Cloud Run)
  └─ /backend/* proxy ──► FastAPI (Cloud Run)
                              ├─ Auth (Firestore sessions, PBKDF2)
                              ├─ Tools (inventory, orders, receiving, matching,
                              │         payables, claims, value_ledger, vision)
                              ├─ Agents (orchestrator + Gemini function calling)
                              └─ Firestore + Secret Manager (GEMINI_API_KEY)
```

**Hard rules**

1. Read / draft = automatic. Commit (send PO, GRN, payment, claim) = human tap.
2. Idempotency keys on approve paths.
3. Untrusted invoice text is data only (vision prompt).
4. Value Ledger amounts come from exception/claim math in code.

Details: [ARCHITECTURE.md](ARCHITECTURE.md)

---

## Stack

| Layer | Tech |
| --- | --- |
| Web | Next.js 15 · React 19 · Tailwind 4 · Lucide |
| API | FastAPI · Pydantic · Uvicorn |
| AI | Gemini tool-calling + vision (`google-genai`) |
| Data | Cloud Firestore · Cloud Storage (invoices) |
| Ops | Cloud Run · Secret Manager · region `asia-south1` |

---

## Local setup

```bash
# 1. Env
cp .env.example .env
# Fill GCP_PROJECT_ID, GEMINI_API_KEY, and Firebase web keys as needed

# 2. Backend
cd backend && uv sync
PYTHONPATH=. uv run uvicorn app.main:app --reload --port 8000

# 3. Frontend (new terminal)
cd frontend && npm i && npm run dev

# 4. Seed demo store (ADC / gcloud auth required)
cd backend && PYTHONPATH=. uv run python scripts/seed.py
```

**Tests**

```bash
cd backend && PYTHONPATH=. uv run pytest -q
```

**Deploy**

```bash
GCP_PROJECT_ID=gdp-event-p5sm7m ./scripts/deploy.sh
```

---

## What is real vs demo

| | |
| --- | --- |
| **Real** | Cloud Run, Firestore, Gemini chat / tools / vision, deterministic invoice↔PO match, approval gates, WhatsApp `wa.me` links, Value Ledger math in code |
| **Demo data** | Seeded Lahore SKUs, suppliers, planted invoice (labelled `is_demo`) |
| **Roadmap** | Full org isolation, Firebase Auth invites, CSV wizard, Platform Admin, Scheduler, 15-invoice eval harness |

In-app: [`/how`](https://vizent-web-welcz4gtxq-el.a.run.app/how) · [`/roadmap`](https://vizent-web-welcz4gtxq-el.a.run.app/roadmap)

---

## Docs

| Doc | Purpose |
| --- | --- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | System shape & key paths |
| [AGENTS.md](AGENTS.md) | Agent roster & guardrails |
| [TEST_REPORT.md](TEST_REPORT.md) | Live smoke + planted-invoice math |
| [MOCK_AUDIT.md](MOCK_AUDIT.md) | What’s mocked vs real |
| [docs/BUILDATHON_SHOWCASE.md](docs/BUILDATHON_SHOWCASE.md) | Judge walkthrough + VO scripts |
| [docs/readme/](docs/readme/) | Screenshots used above |

---

<p align="center">
  <img src="docs/readme/mark.svg" alt="VIZENT mark" width="56" /><br/>
  <sub><b>See clearly. Operate intelligently.</b></sub>
</p>
