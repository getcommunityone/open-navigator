---
pr: 2756
branch: feat/2555-import-saved-directory-pages
title: "feat(scrapers): load state directory pages the owner saved, plus NH and NE PDFs"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: github-actions
head_sha: 8c83f3f7d7013f7089403119105fcbcb9d855544
verdict: approve
---

# PR Review: feat(scrapers): load state directory pages the owner saved, plus NH and NE PDFs

## Summary

Automated review (#648) for PR #2756 on `feat/2555-import-saved-directory-pages`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/scrapers/src/scrapers/state_directories/import_saved.py`
- `packages/scrapers/src/scrapers/state_directories/ne_cities_pdf.py`
- `packages/scrapers/src/scrapers/state_directories/nh_officials_pdf.py`
- `packages/scrapers/tests/test_state_directory_import_saved.py`
- `web_docs/docs/data-sources/jurisdiction-website-matching.md`

## CI Status

See the PR checks on `8c83f3f7d701`.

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
