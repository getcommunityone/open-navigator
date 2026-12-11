---
pr: 3023
issue: 2615
branch: fix/2615-parcel-stop-on-403-429
title: "fix(parcels): attribute harvester stops on 403/429 instead of retrying"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(parcels): attribute harvester stops on 403/429 instead of retrying

## Summary

`extract_parcel_attributes` retried every `requests.RequestException`, 403 and 429 included, up to five times, and sent
no `open-navigator` User-Agent, against AGENTS.md "Scraping". The PR routes every request through one helper that sets
the shared `USER_AGENT` and raises `scrapers.parcels.geometry.SourceRefusedError` on the first 403 or 429, re-raising it
past the retry loop. 5xx and network errors keep their slow retry. The CLI exits 2 on a refusal, matching `geometry.py`.
Offline tests with an injected session prove one request on 403/429 and the User-Agent. Closes #2615.

## Scope of Change

- Files changed: 4 (`extract_parcel_attributes.py`, its README, the new test, `parcel-boundaries-and-tiles.md`)
- Areas touched: packages (scrapers), tests, docs
- Commits: c22cade5 fix(parcels): attribute harvester stops on 403/429 instead of retrying

## CI Status

Not awaited (nightly self-patch). Locally: `packages/scrapers/tests` 634 passed / 3 skipped; full backend 5316 passed /
97 skipped.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: none (test payloads stay in the test file).
- Personal data: none.
- Destructive or bulky changes: none.

## Rubric

- Issue first, branch and PR name the issue: yes (#2615, `fix/2615-…`, `Closes #2615`).
- Contract: reuses `SourceRefusedError` from `geometry.py`, no new public names beyond an optional `session` kwarg.
- Test written first and seen failing: yes (6 failed before the fix).
- Docs with the change: README and `web_docs/docs/development/parcel-boundaries-and-tiles.md`.
- Scraping rules: now compliant (identifies as `open-navigator`, stops on 403/429).
- New code in `packages/`, nothing in `scripts/`: yes.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- `batch_state_parcels.py` catches `Exception` per county, so a refusal ends that endpoint and the batch carries on to
  the next county. Different counties are usually different hosts, so this fits the rule, but several counties sharing
  one ArcGIS Online host would each get one more request after a 429. Worth a follow-up if batches hit shared hosts.
- The file keeps its pre-existing `sys.path` insertion (now also the `src` dir, so `scrapers` imports when run by path)
  and pre-existing ruff findings (EXE001, RUF100). A later cleanup could switch to package imports only.

## Verdict

approve-with-nits
