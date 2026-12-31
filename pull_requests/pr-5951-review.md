---
pr: 5951
branch: fix/5943-current-mayors
title: "fix(officials): past mayors no longer show as current, and mayors with no phone or email do (#5943)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 6d6532de867003ac29cb72d4e03b8ed0c7c3ffe4
verdict: approve
---

# PR Review: fix(officials): past mayors no longer show as current, and mayors with no phone or email do (#5943)

## Summary

Automated review (#648) for PR #5951 on `fix/5943-current-mayors`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/governing_body.py`
- `api/routes/official_contacts.py`
- `dbt_project/contracts/contact_official.odcs.yaml`
- `dbt_project/macros/city_match_key.sql`
- `dbt_project/macros/last_name_key.sql`
- `dbt_project/macros/names_a_person.sql`
- `dbt_project/models/intermediate/int_official_page__council.sql`
- `dbt_project/models/intermediate/int_uscm__mayor.sql`
- `dbt_project/models/marts/_schema_contact_official.yml`
- `dbt_project/models/marts/contact_official.sql`
- `dbt_project/models/staging/stg_openstates__official.sql`
- `dbt_project/tests/assert_city_match_key_names.sql`
- `dbt_project/tests/assert_one_current_mayor_per_place.sql`
- `dbt_project/tests/assert_open_states_ended_term_not_current.sql`
- `pull_requests/pr-5951-review.md`
- `tests/db/test_uscm_mayor_5906.py`
- `tests/test_api_governing_body_officials_245.py`
- `tests/test_api_official_contacts.py`
- `web_docs/docs/development/official-directory-pages.md`

## CI Status

See the PR checks on `6d6532de8670`.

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
