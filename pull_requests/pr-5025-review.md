---
pr: 5025
branch: feat/5022-resident-money-programs
title: "feat(money): add resident incentives, STR fees, and boat/firearm licenses"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: github-actions
head_sha: 2a99cf3580ff4910228c60970fa286d3777c5974
verdict: approve
---

# PR Review: feat(money): add resident incentives, STR fees, and boat/firearm licenses

## Summary

Automated review (#648) for PR #5025 on `feat/5022-resident-money-programs`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/app.py`
- `api/main.py`
- `api/routes/money_programs.py`
- `dbt_project/models/marts/_schema_resident_money_program.yml`
- `dbt_project/models/marts/resident_money_program.sql`
- `dbt_project/seeds/_schema_resident_money_program_curated.yml`
- `dbt_project/seeds/resident_money_program_curated.csv`
- `pull_requests/pr-5025-review.md`
- `tests/test_api_money_programs.py`
- `web_app/src/api/moneyPrograms.ts`
- `web_app/src/components/place/ResidentMoneyPrograms.test.tsx`
- `web_app/src/components/place/ResidentMoneyPrograms.tsx`
- `web_app/src/pages/town/TownEvents.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_docs/docs/data-sources/resident-money-programs.md`
- `web_docs/docs/development/your-town-pages.md`

## CI Status

See the PR checks on `2a99cf3580ff`.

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
