# MOCK_AUDIT.md

Audit date: 2026-12-04. Scope: live Cloud Run demo + repo.

## Findings and disposition

| Item | Status | Action |
| --- | --- | --- |
| Planted `INV-DEMO-PLANTED` extraction (not live vision) | Demo data | Kept, labelled `is_demo` + `planted_scenario`. Vision upload added with planted fallback. |
| Demo invoice image missing | Fixed | `/demo/invoice-clean.svg` (+ PNG placeholders) |
| Oil stockout drifted after GRNs | Fixed | Seed resets `stock_batches` / drafts / idempotency |
| Public `POST /api/admin/seed` | Fixed | Requires owner/manager session |
| Hardcoded forecast fallbacks | Relabelled | `forecast_note` marks estimates |
| Blanket `is_demo: True` on API responses | Partial | Inventory now reflects row flag; demo workspace remains shared |
| Client-supplied `approved_by` / `decided_by` | Accepted for demo | Mutations require login; actor still request field (roadmap: bind to session only) |
| No Value Ledger / claims | Fixed | Implemented |
| Soft multi-tenant (shared catalog) | Honest | Documented on Roadmap — not presented as full isolation |
| Voice = browser STT not Gemini Live | Honest | Works for Urdu demo; Live on Roadmap |

## Still demo-labelled (intentional)

- Seeded Lahore store, 200 SKUs, 5 suppliers, planted PO/invoice/payables
- Shared catalog for new signups (`catalog: shared_demo`)

## Removed / not shown as live product

- Fake testimonials, partner logos, invented metrics — never present
- Unbuilt nav (CSV wizard, Platform Admin) — Roadmap page only
