---
pr: 4315
branch: chore/4300-brand-name-sweep
title: "chore(brand): say CommunityOne Navigator everywhere and guard against the old name"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator (the authoring agent; no separate reviewer)
verdict: approve-with-nits
---

# PR Review: chore(brand): say CommunityOne Navigator everywhere and guard against the old name

## Summary

Replaces the written name "Open Navigator" with "CommunityOne Navigator" in docs, data contracts, code text and root
files, and adds a test that fails when the old name comes back. No package, path, repository name or crawler user agent
changes. The logo is unchanged. Nothing blocking was found.

## Scope of Change

-  304 files changed, 671 insertions(+), 557 deletions(-)
- Areas touched: web_docs / dbt_project (contracts) / packages / web_app / apps / scripts / root files
- Range reviewed: `982fe6029..608ce046c`

## CI Status

| Check | Status on 7f0c6891e |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| Docker Build Test | pass |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean (pre-commit secret scan and the CI scan)
- Fabricated data: clean, no figures change
- Personal data: clean
- Destructive data changes: clean, the only file added outside reviews is a test and none are deleted

## Strengths

- The exceptions list gives a reason per file, and a second test fails when an exception is no longer needed.
- The contract text changes in the generator, so regenerating won't bring the old name back.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `scripts/media/generate_topic_images.py`: the subtitle drawn on topic images is longer now. Images weren't
  regenerated, so check the fit the next time it runs.
- `web_docs/docs/legal/data-deletion.md` still says "Open Navigator", to match the Facebook login app. Rename the app
  first, then the page.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #4300, four parts, story MAP-16.4 |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | Only text edits in `scripts/` |
| Docs | Yes | `brand-name.md` updated |
| Tests | Yes | `tests/test_brand_name.py` |
| Agent rules | Yes | `CLAUDE.md` changes its heading only, at the owner's request |

## Test Coverage

Run locally: core-lib, SEO and brand tests (378 passed, 1 skipped); header and contact tests (10 passed);
`python -m models.odcs --check` (current and valid). The scrapers and datamodels suites didn't finish locally; CI ran them.

## Verdict

**approve-with-nits**: nothing must change first.
