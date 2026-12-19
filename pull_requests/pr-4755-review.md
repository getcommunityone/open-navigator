---
pr: 4755
branch: feat/4687-discover-offload-worker
title: "feat(discover): worker that reads a todo batch and writes done rows (#4687)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: coordinator (same session that wrote the change; replaces the automated stub)
verdict: approve-with-nits
---

# PR Review: worker that reads a todo batch and writes done rows

## Summary

#4695 gave Discover a way to export website reads as `todo` batches and import `done` results, but nothing read a
batch. This PR adds that worker. It reads each site with Discover's own reader through `SiteReadPool`, so the
scraping rules are unchanged, maps the reader's status to the allowed outcomes, and needs no database. A live
30-place sample found a timing bug (waiting for a slot counted against the site timeout), which is fixed with a test.
Review found a second gap, fixed on the branch: a lease was only checked when the batch started. Verdict:
approve-with-nits.

## Scope of Change

- Files changed: 3 plus this review file
- Areas touched: packages (scrapers), web_docs
- Range reviewed: `origin/main..bc6fd7205` plus the review-fix commit

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on the review commit |
| Documentation Build | pending on the review commit |
| Backend Tests | pending on the review commit |
| API Types | pending on the review commit |
| PR conventions | pending on the review commit |

The merge waits for these to be green on the head commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. Gitleaks passed in the pre-commit hook. No cookies file or keys are read.
- **Fabricated data in a served path:** clean. No `api/` or `web_app/` change. The sample figures in the doc are
  from the measured run on 2026-12-19.
- **Personal data and privacy:** clean. Government websites only.
- **Scraping rules:** unchanged. The worker calls the existing reader: `open-navigator` user agent, one read at a
  time per host, `403`/`429`/bot check end the read and are never stamped. YouTube fetches stay refused in Azure.
- **Destructive or bulky data changes:** none. The worker writes a local JSONL file; nothing is imported or stamped.

## Strengths

- No second copy of the scraping logic: the worker is a thin loop over `read_site`.
- The outcome mapping is pure and tested for every reader status.
- The round-trip test proves a `done` file the worker writes is accepted by `import_done_jsonl`, and that a `429`
  is never stamped.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

1. **Fixed on the branch.** `run_worker` checked `lease_until` only when the batch started. A batch longer than the
   lease (2 hours by default) could read a host after this machine took it back, breaking "one host, one machine".
   The lease is now checked again when each read starts
   (`test_a_lease_that_runs_out_while_waiting_skips_the_read`).

### 🔵 Nit (Minor)

1. `one()` reports a read that raised as `error` without the exception class in the `done` row; only the log has
   it. Fine for now; add an `error_kind` field if Azure runs show many errors.
2. All of a batch's tasks are created up front with `asyncio.gather`. Fine at the planned batch size (thousands);
   revisit if batches grow to hundreds of thousands.

## Verification

- `pytest packages/scrapers/tests/test_discover_offload_worker_4687.py packages/scrapers/tests/test_discover_offload*.py`:
  12 passed.
- `ruff check` and `ruff format --check` clean on the changed files.
- Live sample, 30 New York places, pool 8: median 117 s a site after the timing fix.

## Verdict

**approve-with-nits**
