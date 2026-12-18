---
pr: 4410
branch: fix/4409-nonprofit-page-links
title: "fix(nonprofits): link each nonprofit found to its page here, where giving starts"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-opus-5-5 (/pr-review)
head_sha: ace80ad9de1a0c4654afa04d1e2be1dc1178e9d8
verdict: approve-with-nits
---

# PR Review: link each nonprofit found to its page here (#4409)

## Summary

The Nonprofits search listed organizations with no way through to their page on our site, so the give flow could not
be reached from a search (found by the visitor journey tests, #4392). The API now adds `master_org_id` to each result
that has one of our organization pages, and the name links to `/organizations/<id>` only then.

## Scope of change

- `api/routes/organizations.py`: `pages_for_eins()` and `with_org_pages()`. One query per search, by
  `master_org_id = ANY($1)` (indexed). The `ein` column took 4.5 s locally, so it is not used.
- `api/main.py`, `api/app.py`: both nonprofit search handlers call `with_org_pages`.
- `web_app/src/pages/Nonprofits.tsx`: `NonprofitName` links only when a page exists; otherwise plain text.
- Tests: `tests/test_nonprofit_org_pages_4409.py` (3), `Nonprofits.test.tsx` (5). Doc: `site-map.md`.

## Checks

- Local: 3 Python tests and 5 web tests passed. In the browser (production build, local API), 24 of the 25
  Tuscaloosa results link to a page, and the link opens the organization page at 390 and 1280 px wide.
- CI: see the PR's checks on `ace80ad9de1a`.

## Rules

- Neutrality (#4310): a link is not a give link. Giving still depends on the organization page's own check, which
  shows a give link only for an organization matched to its own EIN on the IRS list. Nothing here adds a give link
  for a place of worship or a political group.
- No invented data: a result without a page has no link; nothing is guessed.
- Privacy: organizations only, no personal data.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

- `organizations.py` already fails 51 ruff rules; the 6 new lines follow the file's existing style. A cleanup of the
  whole file is separate.
- Locally the give button doesn't show because `/api/donations/config` is off on this machine. The journey test
  stands in for that answer and says so.

## Verdict

**approve-with-nits**
