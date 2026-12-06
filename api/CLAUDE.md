# api — Backend Rules

Loaded when working under `api/`. Moved from the root `CLAUDE.md`; the root rules still apply.

## Match evidence on filtered results (MANDATORY)
Any search/filter SQL leg that returns results for a content filter must emit a verbatim `ts_headline(... StartSel=<mark>, StopSel=</mark>)` snippet in the result's `description`, for every result type it can return. Canonical: `api/routes/search_postgres.py`. Full rule (frontend side included): `web_app/CLAUDE.md`.

## FastAPI → OpenTelemetry
Use OpenTelemetry for all FastAPI services:
```python
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

FastAPIInstrumentor.instrument_app(app)
tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("operation-name") as span:
    span.set_attribute("key", value)
```
- Instrument at app startup via `FastAPIInstrumentor`.
- Use spans for discrete operations (DB queries, external calls, enrichment steps).
- Export to OTLP collector; fall back to console exporter in development.
