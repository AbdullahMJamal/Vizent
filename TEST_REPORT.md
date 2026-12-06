# TEST_REPORT — VIZENT Tier A Showcase

**Date:** 2026-12-04 · **Project:** `gdp-event-p5sm7m` · **Region:** `asia-south1`

| Service | Revision | URL |
| --- | --- | --- |
| API | `vizent-api-00019-dr8` | https://vizent-api-welcz4gtxq-el.a.run.app |
| Web | `vizent-web-00012-njw` | https://vizent-web-welcz4gtxq-el.a.run.app |

**Credentials:** `manager@vizent.store` / `Vizent@2026`

## Frontend smoke (live)

All `200`: `/`, `/login`, `/receiving`, `/value-ledger`, `/how`, `/roadmap`, `/approvals`, `/demo/invoice-clean.svg`, `/demo/invoice-clean.png`, `/demo/invoice-messy.png`.

## Expected math (planted `INV-DEMO-PLANTED`)

| Exception | Calc | PKR |
| --- | --- | --- |
| Overcharge (oil) | (1950−1800)×60 | 9,000 |
| Shortage (rice) | (20−18)×1450 | 2,900 |
| Arithmetic (sugar) | 8000−7200 | 800 |
| **Claim / ledger total** | | **12,700** |

Match still surfaces 4 types (`PRICE_MISMATCH` + `PRICE_INCREASE` + short + arithmetic); claim/ledger dedupe price once.

## Three consecutive live demo runs

Each run: seed → oil stockout check → invoice match → draft/approve claim → approve receipt → Value Ledger → Roman Urdu payables chat.

| Run | Seed | OIL-5L | Match exceptions | Claim PKR | Ledger PKR | GRN | Chat citations | Pass |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | ok | 18 / 1.51d / stockout_risk | 4 (via claim path) | 12,700 | 12,700 | GRN-5645EA10 | PAY-OVERDUE-001, PAY-OPEN-001, PAY--PLANTED | ✅ |
| 2 | ok | 18 / 1.51d / stockout_risk | PRICE_MISMATCH, PRICE_INCREASE, SHORT_DELIVERY, ARITHMETIC_ERROR | 12,700 | 12,700 | GRN-80B64BA9 | same | ✅ |
| 3 | ok | 18 / 1.51d / stockout_risk | same 4 | 12,700 | 12,700 | GRN-51F7B945 | same | ✅ |

**Ledger by kind (all runs):** overcharge 9,000 · shortage 2,900 · arithmetic 800. No double-count of price exceptions.

**Chat sample (Roman Urdu):** payables named with amounts and due dates; tools `list_payables`; citations present.

**Post-receive oil:** stock_qty 78 (18 + 60).

## Fixes verified this pass

- Seed wipe of stock batches / GRNs / exceptions / claims / value_ledger / idempotency → oil reliably ~18 units.
- `POST /api/admin/seed` requires owner/manager session.
- Claim + invoice-approve ledger path dedupes `PRICE_MISMATCH`/`PRICE_INCREASE` per product → **12,700** not 21,700.

## Unit / local

`cd backend && PYTHONPATH=. uv run pytest -q` (run in CI/local with ADC as needed).

## Showcase definition of done

Judge can: login → oil near stockout → match planted invoice → draft/approve claim → approve receipt → Value Ledger PKR → ask *“Humein kis supplier ko is hafte kitna dena hai?”* → cited answer. Verified on live URL ×3.
