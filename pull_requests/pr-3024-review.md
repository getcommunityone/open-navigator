---
pr: 3024
issue: 2224
branch: fix/2224-person-pages-noindex
title: "fix(seo): person pages are noindex unless the person is a public official"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(seo): person pages are noindex unless the person is a public official

## Summary

Every `/person/<id>` page used to go out with `index, follow`, because `/person/` was in `indexablePrefixes`. That
included a private resident's page, which AGENTS.md ("Privacy and data ethics") forbids. The server now treats a
person page as `noindex, follow` by default. `api/seo_detail.py` reads the person's row in `public.person_government`
(the table `api/routes/people.py` reads for the page) and gives `index, follow` only when that row exists. If the role
is unknown, or the lookup fails or times out, the page stays `noindex`. `/person/` is out of `indexablePrefixes`, so
client-side navigation never upgrades a person page. Closes #2224. Approve, with nits.

## Scope of Change

- Files changed: 7 (+143 / -3)
- Areas touched: api (SEO meta), tests, web_app SEO data and test, web_docs (two pages)
- Commits: f359ec24 fix(seo): person pages are noindex unless the person is a public official

## CI Status

Not waited for (nightly self-patch). Local: backend `pytest` 5315 passed, 97 skipped; `npx vitest run` 2287 passed;
ruff check clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: none.
- Fabricated data: none. A person page keeps the site's default title and description, and nothing is filled in.
- Personal data: the change narrows exposure. The SQL reads only `person_id` and `title` from the public official
  subtype, and returns nothing to the page beyond the robots value.
- Destructive data changes: none.

## Strengths

- Fails closed. Every unknown path (no lookup yet, the warehouse down, a timeout, no row) ends in `noindex`, and a
  test covers each one.
- Reuses the existing detail-meta cache, timeout and back-off, so person pages can't queue behind a slow warehouse.
- Existing tests are untouched: `parse_detail("/person/1") is None` and the sitemap-kinds set still hold, because
  the person lookup sits beside `parse_detail` rather than inside it.
- Handles OCD membership ids with an encoded slash (`ocd-membership%2F…`), which is how search results link them.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- A no-row answer is cached for `DETAIL_TTL_S` (an hour), not the ten minutes used for a missing record, so a newly
  loaded official can stay `noindex` for up to an hour. That errs toward privacy, so this is fine.
- An official's page still carries the site's default title. Giving it a name-and-office title is a separate SEO
  improvement, not part of this issue.
- `ruff format --check` flags lines in `api/seo.py` and `tests/test_seo.py` that were already unformatted on `main`.
  This PR doesn't reformat them, to keep the diff small.

## Repo-Rule Compliance

| Rule | Status |
|---|---|
| Issue first; branch and PR name it | ✅ #2224, `fix/2224-…`, `Closes #2224` |
| Conventional Commits | ✅ |
| Privacy and data ethics | ✅ the change enforces it |
| No fabricated data | ✅ |
| Docs with the change | ✅ `people-claim-and-privacy.md`, `seo-sitelinks.md` |
| New Python not in `scripts/` | ✅ |
| Reads `public`, never `bronze`/`gold` | ✅ `person_government` |

## Test Coverage

Five new offline tests in `tests/test_seo.py`:
- no warehouse gives noindex;
- an official, with the lookup mocked and the encoded slash id, gives index;
- a private or unknown person gives noindex;
- a failed lookup gives noindex;
- the builder itself.

One new vitest case in `routeMeta.test.ts`. Each was seen to fail before the fix. The real `person_government` query
was not run against Postgres.

## Verdict

approve-with-nits
