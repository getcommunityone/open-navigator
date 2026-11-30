---
pr: 1606
branch: feat/1605-about-page
title: "feat(web): public /about page with the 501(c)(3) ownership statement, mission and contact"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: frontend-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(web): public /about page with the 501(c)(3) ownership statement, mission and contact

## Summary
Adds a public `/about` page stating that CommunityOne Navigator (operating as CommunityOne) is a 501(c)(3) nonprofit
and the official owner and operator of communityone.com, with the mission and contact details. It also makes the page
indexable (`routes.json`), adds a footer link and extends the Organization JSON-LD. Every fact on the page traces to
something the site already publishes, so nothing is fabricated. CI is green on the code commit. The one gap, no test
pinning `/about` as indexable, was fixed during review with a regression test (df53e628). Approve with nits.

## Scope of Change
- Files changed: 7 (+190 / -0, including the review's test and this file)
- Areas touched: web_app, tests
- Commits:
  - fcdb3043 feat(web): public /about page with the 501(c)(3) ownership statement, mission and contact
  - 22f045a5 docs(pr-1606): auto-write rubric review [skip review]
  - df53e628 test(seo): /about is indexable and in the sitemap; rubric review for #1606
- Range reviewed: `5b72f1dd..df53e628`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | ✅ success (fcdb3043) |
| Backend Tests (Python) | ✅ success (fcdb3043) |
| Documentation Build (Docusaurus) | ✅ success (fcdb3043) |
| API Types (OpenAPI -> TypeScript) | ✅ success (fcdb3043) |
| Docker Build Test | skipped (no Docker changes) |
| PR conventions | ✅ success (fcdb3043) |
| Runs on later commits | Pending or awaiting workflow approval; test and review files only |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in added lines.
- **Fabricated data:** clean. Each claim was checked against an existing source:
  - EIN 42-2467803, the ProPublica link and "Tuscaloosa, Alabama": `SiteFooter.tsx`.
  - Email: `utils/contact.ts`.
  - Social accounts: `routes.json` `sameAs`.
  - Apache 2.0: `routes.json` `/opensource`.
  - The mission sentence: the existing JSON-LD description.
  - The ownership statement: the owner's text, verbatim.
  - No street address was added (none exists in the repo).
- **Personal data:** clean. The contact address is the site's existing public contact (`CONTACT_EMAIL`), already
  shown site-wide. Nothing is stored or logged.
- **Privacy and data ethics:** clean.
- **Destructive or bulky data changes:** none.

## Strengths
- Facts are reused from their existing sources (`CONTACT_EMAIL`, `routes.json` `sameAs`) rather than retyped.
- The page catches the real SEO trap: without the `routes.json` entry, `api/seo.py` serves unknown paths `noindex`.
- `nonprofitStatus: Nonprofit501c3`, `taxID` and the `PostalAddress` shape are valid schema.org.
- Semantic markup: one `h1`, sections labelled, contact details as `dl`.
- Route placement is correct: inside the public `Layout` (`App.tsx`) and before the `*` catch-all.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **No regression test for indexability** (`tests/test_seo.py`). Verified: with the base `routes.json`,
  `route_meta("/about")` returns `noindex, follow`. **Fixed in df53e628:**
  `test_about_page_is_indexable_and_in_the_sitemap` asserts `index, follow`, the canonical, the description and
  the sitemap entry. It failed against the base `routes.json` and passes on this branch.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/pages/About.tsx:26`: `new URL(url)` would throw on a malformed `sameAs` entry and blank the page.
  All six current entries are valid, so the risk is theoretical. A try/catch fallback to the raw URL would harden it.
- `About.tsx` "Official accounts" links: an `aria-label` such as "CommunityOne on LinkedIn" would read better in a
  screen reader.
- The EIN and location are now hardcoded in three places (footer, About, JSON-LD). A shared constant, or a test that
  they agree, would stop drift.
- Mission wording is reused from the JSON-LD, not a board-approved statement. The owner may want to replace it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1605 has all four parts; branch `feat/1605-about-page`; `Closes #1605` |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | See scan |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter | n/a | Not a scoped surface |
| Match evidence on filtered tiles | n/a | |
| Docs | ✅ | No behaviour, contract or data-grain change; route documented in `routes.json` |
| Telemetry and logging | n/a | Static page; route-change telemetry is app-wide |
| Tests | ✅ | Regression test added in df53e628 |
| Shared libraries | n/a | |

## Test Coverage
Run locally on the branch (no database):
- `tests/test_seo.py`: 26 passed, including the new test, which fails against the base `routes.json`.
- `web_app/src/utils/routeMeta.test.ts`: 17 passed.
- `npx tsc --noEmit` and `eslint` are clean.

The page was also rendered in a browser on Vite: title "About | CommunityOne", footer link works, no console errors.
No component test covers `About.tsx` rendering.

## Verdict
**approve-with-nits.** Nothing blocking. The important gap is fixed, and the nits can follow.
