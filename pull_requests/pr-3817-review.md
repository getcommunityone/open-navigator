---
pr: 3817
branch: chore/1311-topic-upcoming-freshness
title: "chore(dbt): warn when topic_upcoming has not been rebuilt in 2 days"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: chore(dbt): warn when topic_upcoming has not been rebuilt in 2 days

## Summary
This adds a warn-level `dbt_utils.recency` test (tag `freshness`) on `topic_upcoming.built_at` with a 2-day interval.
That's the last open line of #1311: the nightly `tag:serving` build and the Neon allow-list were already in place,
and the PR body traces both. Docs are updated in the freshness table and on the topic-upcoming page. No model SQL
changes. It's held for the owner's dbt merge window under the cloud-worker rule. Approve.

## Scope of Change
- Files changed: 3 (+~16 / -1)
- Areas touched: dbt_project (schema yml), web_docs
- Commits: chore(dbt): warn when topic_upcoming has not been rebuilt in 2 days
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | queued at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean. Destructive data changes: clean (a test only).

## Strengths
- Reuses the repo's existing recency pattern and tag, so the nightly freshness step runs it with no change to that
  step.
- At warn severity a stale table is named without failing the nightly build.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `dbt parse` couldn't run in the cloud session (`hub.getdbt.com` blocked). The block matches the existing recency
  tests key for key; run `dbt test --select topic_upcoming` locally before merging.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `chore/1311-…`; `Closes #1311` |
| Conventional Commits | ✅ | |
| dbt for transformations | ✅ | dbt test |
| Keys | ✅ | unchanged (PK and FKs already declared) |
| Docs | ✅ | data-freshness.md, topic-upcoming.md |
| Tests | ✅ | the change is a test |

## Test Coverage
YAML loaded and checked by hand against two existing recency tests. Not run against the warehouse.

## Verdict
approve. Held (`hold: dbt rebuild`) for the owner to merge.
