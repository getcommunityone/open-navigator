---
pr: 1560
branch: feat/1559-seo-body-fallback
title: "feat(seo): server-render heading, description and section links into #root"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: api-specialist subagent (read-only) and coordinator
verdict: approve
---

# PR Review: feat(seo): server-render heading, description and section links into #root

## Summary
The SPA shell used to send crawlers an empty `<div id="root"></div>`. This PR fills it with the route's heading, its description, and plain links to the sitemap sections. `createRoot` replaces that text when the app mounts. Every value comes from the same route meta as the head tags, so no data is made up, and every value is HTML-escaped. The read-only reviewer found no Critical issues. Its two Important findings (a visible unstyled flash before mount, and a silent no-op if the shell's markup changes) are fixed in `ba2558f8`. Verdict: approve.

## Scope of Change
- Files changed: 4 (+163 / -1, not counting this review file)
- Areas touched: api, web_app (`index.html` inline style only), web_docs
- Commits:
  - `2bfb555d` feat(seo): server-render heading, description and section links into #root
  - `6371720f` docs(pr-1560): auto-write rubric review [skip review]
  - `ba2558f8` fix(seo): style the #root fallback, warn when the shell has no empty root
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | See PR checks on the head commit; merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The body repeats only routes.json and story copy that are already in the head meta.
- **Personal data:** clean.
- **Destructive changes:** clean.

## Strengths
- One source for head and body (`route_meta`), so they can't drift apart.
- No hydration and no build change. `createRoot` discards the fallback.
- It covers every deploy path: the HF nginx route to `/api/spa-shell`, and both Databricks entry points in `api/main.py`, which go through `spa_response` → `render_index`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
- **Fixed:** `api/seo.py` `render_body`. The fallback showed as unstyled text and a bulleted link list before the ~3 MB bundle mounted. Verified: `index.html` had no CSS for it. Fix: an inline `<style>` for `[data-seo-fallback]`. It styles the block without hiding it, so it can't read as cloaking.
- **Fixed:** `api/seo.py` `render_index`. If the shell's markup changed, `re.sub` silently did nothing. It now logs a warning, and a new test covers a root div that contains whitespace.

### 🔵 Nits / suggestions (Minor)
- **Fixed:** the core-page test now asserts that the h1 plus ` | CommunityOne` equals the title exactly, not just a prefix of it.
- **Left as is:** the `_Body` test parser tracks only one tag, which is enough for the flat markup this produces. Private `nofollow` pages still get the h1 and p but no links, which is harmless.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #1559 has all four parts; branch and `Closes #1559` |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | n/a, extends the existing `api/seo.py` |
| dbt for transformations | ✅ | n/a |
| Docs | ✅ | `operations/seo-sitelinks.md` row added; docs build passes |
| Telemetry and logging | ✅ | Existing `seo.spa-shell` span; loguru warning |
| Tests | ✅ | 6 new tests, all of which would fail before this change |

## Test Coverage
- `uv run pytest tests/test_seo.py`: 25 passed.
- `ruff check` and `ruff format --check` are clean.
- `web_docs` `npm run build` succeeded.
- The `web_app` build wasn't run locally. Only an inline `<style>` changed in `index.html`, and CI's Frontend Build covers it.

## Verdict
approve
