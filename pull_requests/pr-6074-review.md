---
pr: 6074
branch: feat/6065-council-history-nightly
title: "feat(officials): read council lists every night and keep their dated history (#6065)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: github-actions
head_sha: ef4f7425146204096b01eb4efe54e1ca48a292db
verdict: approve
---

# PR Review: feat(officials): read council lists every night and keep their dated history (#6065)

## Summary

Automated review (#648) for PR #6074 on `feat/6065-council-history-nightly`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `dbt_project/contracts/council_member_term.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/ensure_official_page_tables.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_council_member_term.yml`
- `dbt_project/models/marts/council_member_term.sql`
- `dbt_project/models/staging/_schema_stg_official_page.yml`
- `dbt_project/models/staging/_staging.yml`
- `dbt_project/models/staging/stg_official_roster__sighting.sql`
- `packages/core-lib/src/core_lib/notify/daily_brief.py`
- `packages/core-lib/tests/test_daily_brief_officials_6065.py`
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`
- `packages/hosting/src/hosting/officials_nightly.py`
- `packages/hosting/systemd/officials-nightly.service`
- `packages/hosting/systemd/officials-nightly.timer`
- `packages/hosting/tests/test_officials_nightly_6065.py`
- `packages/scrapers/src/scrapers/officials/archive_history.py`
- `packages/scrapers/src/scrapers/officials/crawl.py`
- `packages/scrapers/src/scrapers/officials/history.py`
- `packages/scrapers/src/scrapers/officials/read_pages.py`
- `packages/scrapers/src/scrapers/officials/roster.py`
- `packages/scrapers/tests/test_council_crawl_3052.py`
- `packages/scrapers/tests/test_council_history_6065.py`
- `pull_requests/pr-6074-review.md`
- `web_docs/docs/development/job-alerts.md`
- `web_docs/docs/development/official-directory-pages.md`
- `web_docs/docs/development/start-all.md`

## CI Status

See the PR checks on `ef4f74251462`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
