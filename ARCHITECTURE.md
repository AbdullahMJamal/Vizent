# ARCHITECTURE.md

```
Browser (Next.js Cloud Run)
  └─ /backend/* proxy ──► FastAPI Cloud Run
                              ├─ Auth (Firestore sessions, PBKDF2)
                              ├─ Tools (inventory, orders, receiving, matching,
                              │         payables, claims, value_ledger, vision)
                              ├─ Agents (orchestrator + Gemini function calling)
                              └─ Firestore + Secret Manager (GEMINI_API_KEY)
```

## Principles

- **Deterministic money/qty/match** in Python tools.
- **Gemini** for language, routing, vision extract — not for totals.
- **Soft tenancy:** shared demo catalog for judges; new stores tagged; full `org_id` rules on Roadmap.
- **Audit:** `agent_runs` collection via `log_agent_run`.

## Key paths

- API: `backend/app/routers/api.py`, `auth.py`
- Agents: `backend/app/agents/orchestrator.py`, `tool_registry.py`
- Seed: `backend/scripts/seed.py`
- Web: `frontend/app/*`, `frontend/components/AssistantDock.tsx`
