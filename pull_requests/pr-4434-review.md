---
pr: 4434
branch: feat/4425-wikidata-nicknames-all
title: "feat(places): show every Wikidata nickname, and find a town by its nickname in search (#4425)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: github-actions
head_sha: 2b766c3c4216e2e7df33f872caec71f003b1d9ca
verdict: approve
---

# PR Review: feat(places): show every Wikidata nickname, and find a town by its nickname in search (#4425)

## Summary

Automated review (#648) for PR #4434 on `feat/4425-wikidata-nicknames-all`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/search_postgres.py`
- `dbt_project/contracts/place_nickname.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/dbt_project.yml`
- `dbt_project/models/marts/_schema_place_nickname.yml`
- `dbt_project/models/marts/place_nickname.sql`
- `dbt_project/seeds/_schema_place_nickname_approval.yml`
- `dbt_project/seeds/_schema_place_nickname_hidden.yml`
- `dbt_project/seeds/place_nickname_hidden.csv`
- `tests/test_api_search_place_nicknames_4425.py`
- `web_docs/docs/data-sources/citations.md`
- `web_docs/docs/data-sources/wikidata-place-nicknames.md`
- `web_docs/docs/development/site-map.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `2b766c3c4216`.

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
