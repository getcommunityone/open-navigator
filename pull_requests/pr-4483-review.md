---
pr: 4483
branch: cursor/fix-4231-openpublica-nightly-dbt-c8ad
title: "fix(hosting): rebuild Open Publica serving models after nightly pull (#4231)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: the authoring agent (no separate reviewer)
head_sha: 0e944c21804d99b2d1c16d732f810e75966be584
verdict: approve-with-nits
---

# PR Review: fix(hosting): rebuild Open Publica serving models after nightly pull (#4231)

## Summary

After the nightly Open Publica bronze pull succeeds, a separate systemd oneshot rebuilds named
staging/mart models through `dbt_guard` with zero wait, so new meetings and their site-facing
vote/comment/source-map tables reach the local serving layer without a hand-run dbt. Owner
warehouse timing (2026-12-18) for a broader lock set was 15m41s — under 30m, no incremental.
Nothing blocking was found. The author wrote this review, so it isn't an independent read.

## Scope of Change

- `hosting.openpublica_nightly_build` + tests
- systemd units under `packages/ingestion/systemd`
- `web_docs/docs/data-sources/openpublica.md` (timing + expanded model list)

## Rubric

### Correctness

- Named model list includes spoken-date upstream, meeting mart, votes/comments (+ their
  summary/speaker intermediates), YouTube mirror, and `meeting_source_map` (+
  `int_meeting_copy__overlap`) — the tables the owner named on the PR as site-read.
- Busy → exit 0; dbt non-zero fails only the rebuild unit (`OnSuccess=`).

### Tests

- Unit tests cover expanded model list, dry-run, busy skip, seed-then-run order.

### Docs / ops

- Measured 15m41s recorded; incremental not required.

## Verdict

`approve-with-nits` — ready for required CI after the model-list expansion.
