---
pr: 2334
branch: feat/2281-mcp-server-openpublica
title: "feat(mcp): Open Publica-compatible MCP server over the public API"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review, read-only subagent + verification)
head_sha: 8ba2ba0a
verdict: approve-with-nits
---

# PR Review: feat(mcp): Open Publica-compatible MCP server over the public API

## Summary

`packages/mcp-server` (`navigator_mcp`) is a read-only MCP server over the public Open Navigator API. Its 12 meeting tools match Open Publica's MCP server, and two more tools cover documents. On HTTP it has per-IP rate limits. Closes #2281.

I reviewed the first version as request-changes: it credited meetings to the wrong government, and the lock file was stale. Fix commit `8ba2ba0a` resolves both, along with the should-fix findings.

## Scope of Change

- `packages/mcp-server/**`: package, tools, place resolver, API client, PDF reader, HTTP app, tests, `server.json`
- `uv.lock`
- `web_docs/docs/development/mcp-server.md`

## CI Status

The first head was green apart from PR conventions, which failed only because this review file was missing. Locally:

- 24 tests pass (5 new).
- ruff is clean.
- `uv lock --check` is consistent.
- Live against the public API:
  - Tuscaloosa lists only its own meetings.
  - Tuscaloosa County lists 0 (it used to list every Alabama meeting).
  - Search results are all Tuscaloosa's.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Personal data:** clean. ZIPs and coordinates pass through and are never stored or logged.
- **Destructive changes:** clean.
- **Fabricated data:** clean after the fix. The first version mis-attributed meetings (F1).

## Strengths

- **Consistent errors:** bad ids, bad dates and API failures come back as MCP tool errors with a way forward.
- **Polite API client:** User-Agent, a gap between calls, `Retry-After` honoured, bounded retries.
- **Pinned contract:** a fixture copied from Open Publica's `tools/list` keeps the tool names and arguments from drifting.

## Findings

### 🔴 Blocking (Critical)

- **F1 (fixed).** Meetings were credited to the wrong government. Counties fell back to a state-only filter, and the API's city filter is a substring match.
  - **Fix:** rows are kept only when they name the requested government, and counties send their own name.
- **F2 (fixed).** `uv.lock` was missing `uvicorn`. It is now regenerated, and `uv lock --check` passes.

### 🟡 Should fix (Important)

- **F3 (fixed):** at most 10 `government_ids` per call.
- **F4 (fixed):** lists and stats read up to 5 pages of 100, so `has_more` and `total_meetings` are right. A note says when the cap is hit.
- **F5 (fixed):** names resolve only on an exact title match.
- **F6 (fixed):** PDFs are streamed and stop at the 40 MB cap.
- **F7 (fixed):** PDFs are read with pypdf (BSD) instead of PyMuPDF (AGPL).

### 🔵 Nit (Minor)

- **Fixed:**
  - the resolver cache is bounded and refreshed hourly;
  - `video:<id>` accepts only YouTube ids;
  - `topics` is null, not `[]`;
  - the stale #2283 auto-review is removed;
  - the `--host` behaviour behind a proxy is documented.
- **Open:** `summary_preview` carries the matching passage rather than a summary. The key mirrors Open Publica's, so it stays. Worth a docs line later.

## Verdict

**approve-with-nits.** No blocking findings remain. Merge after #2333, whose rate limiter `test_http_app.py` uses (that test skips until then).
