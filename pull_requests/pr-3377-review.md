---
pr: 3377
branch: fix/1746-ga-contact-golden
title: "fix(scrapers): contact extractor parses a page once and drops non-person rows; GA goldens move into git (#1746)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: eb8f848d425019dbc592cd95c2071b2b1dd3520f
verdict: approve
---

# PR Review: fix(scrapers): contact extractor parses a page once and drops non-person rows; GA goldens move into git (#1746)

## Summary

Automated review (#648) for PR #3377 on `fix/1746-ga-contact-golden`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/discovery/contact_extract_from_html.py`
- `tests/fixtures/contact_extract/ga_goldens/appling_13001.json`
- `tests/fixtures/contact_extract/ga_goldens/atkinson_13003.json`
- `tests/fixtures/contact_extract/ga_goldens/bacon_13005.json`
- `tests/fixtures/contact_extract/ga_goldens/baker_13007.json`
- `tests/fixtures/contact_extract/ga_goldens/baldwin_13009.json`
- `tests/fixtures/contact_extract/ga_goldens/banks_13011.json`
- `tests/fixtures/contact_extract/ga_goldens/barrow_13013.json`
- `tests/fixtures/contact_extract/ga_goldens/bartow_13015.json`
- `tests/fixtures/contact_extract/ga_goldens/ben_hill_13017.json`
- `tests/fixtures/contact_extract/ga_goldens/berrien_13019.json`
- `tests/test_ga_contact_scraper_regression.py`
- `web_docs/docs/development/official-contacts.md`

## CI Status

See the PR checks on `eb8f848d4250`.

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
