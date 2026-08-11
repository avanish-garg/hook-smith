# HookSmith

Webhook-triggered workflow automation. Ingest events, classify intent with an LLM, enrich records, update storage, and draft follow-up emails — a lightweight Zapier-style backend.

**Stack:** FastAPI · n8n workflow · MongoDB/SQLite

## Quick start

```bash
docker compose up
# or
cd backend && pip install -r requirements.txt && uvicorn app.main:app --reload
```

Point your webhook producer at `/enrich` or `/classify` with the configured API key.
