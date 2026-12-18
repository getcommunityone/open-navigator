---
pr: 4454
branch: cursor/fix-4439-madison-al-municode-c8ad
title: "fix(scrapers): keep Madison AL Municode portal off Madison MO"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator (cloud overnight worker)
verdict: approve-with-nits
---

# PR Review: fix(scrapers): keep Madison AL Municode portal off Madison MO

## Summary

The survey could attach a Municode portal whose host encodes one state (e.g. `madison-al.municodemeetings.com`) to a same-named place in another state. This PR rejects those hosts in `vendor_page_matches` / probe final-URL checks / homepage source filtering, adds a documented bronze repair CLI+SQL for the Madison AL/MO misfile, pins the `-al.` guard in a unit test, and updates the Municode reader doc. The regression test passes locally. Verdict is **approve-with-nits**: no blocking findings; apply the warehouse repair on a machine with Postgres, and note PR-conventions may fail on `cursor/` branches until #4453 merges.

## Scope of Change

- Files changed: packages scrapers discovery + web_docs + review
- Areas touched: packages (scrapers discovery), web_docs
- Commits: see `git log origin/main..HEAD`
- Range reviewed: `origin/main..HEAD` on `cursor/fix-4439-madison-al-municode-c8ad`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending / see PR checks |
| Documentation Build | pending / see PR checks |
| Backend Tests | pending / see PR checks |
| API Types | pending / see PR checks |
| PR conventions | may fail on `cursor/` prefix until #4453 merges (expected) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean
- **Fabricated data:** clean (no served UI/API numbers)
- **Personal data / privacy ethics:** clean
- **Nonprofit / neutrality:** clean
- **Destructive or bulky data changes:** clean — repair uses targeted `UPDATE`/`DELETE` of the wrong MO meeting-source duplicate only; documented, idempotent, local-warehouse CLI; no `data/cache/` deletes

## Strengths

- Guard matches the Done when: hyphen-encoded host state (`-al.`) cannot map to another state
- Final-URL check covers same-name redirects (probe `madison-mo` → final `madison-al`)
- Repair is explicit SQL + dry-run CLI, not a casual warehouse wipe
- Regression test names #4439 and covers probe/final URL mismatch
- Docs updated where the misfile was already called out

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None that block merge of the code guard. Warehouse `--apply` must still be run where the local DB holds the bad row (not possible in this environment; connection refused on `:5433`).

### 🔵 Nits / suggestions (Minor)

1. **Hyphen-only state extraction.** Concatenated wrong-state slugs (`pasadenatx` under Pasadena CA) are not rejected by `vendor_host_state_code` (by design, to avoid `franklin` → Indiana). Acceptable for #4439; a follow-up could tighten concatenated slugs with a place-name check if needed.
2. **History table.** The repair does not rewrite `bronze_jurisdiction_meeting_source_history` (generated PK). Current + platform meetings are the Done when surfaces; history can be closed in a later repair if rows remain open under MO.
3. **Issue claim comment.** GitHub returned 403 for issue comments from this session; the branch/PR still name #4439.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Closes #4439; issue has four parts; Story SRC-3.1 |
| Branch naming | Yes | `cursor/fix-4439-madison-al-municode-c8ad` (cloud form; conventions PR #4453) |
| Conventional Commits | Yes | `fix(scrapers): …` |
| New Python in `packages/` | Yes | CLI is `python -m scrapers.discovery.repair_madison_al_municode` |
| No fabricated data | Yes | |
| Docs | Yes | `web_docs/docs/development/meeting-platform-readers.md` |
| Tests | Yes | Regression for `-al.` → other state |
| Shared libraries | Yes | scrapers survey tests run locally |

## Test Coverage

- Added `test_vendor_host_state_al_never_maps_to_another_state`
- Ran that test + `test_vendor_page_must_name_government_and_state` — passed
- Broader `test_survey_meeting_sources.py` — 130+ passed after `psycopg2` available
- Repair CLI not executed against a live warehouse (DB down here)

## Verdict

**approve-with-nits** — merge the code guard once required CI is green; operators apply `python -m scrapers.discovery.repair_madison_al_municode --apply` on the local warehouse to finish the Done when data rows. PR-conventions failure on `cursor/` is expected until #4453 lands.
