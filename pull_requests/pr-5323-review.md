---
pr: 5323
issue: 5309
branch: fix/5309-news-detail-without-local-table
title: "fix(api): serve news_story detail when place_local_news is absent"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

# PR #5323 review: serve news_story detail when place_local_news is absent

## Summary

`GET /api/news/{news_story_id}` ran one query that LATERAL-joined `place_local_news`. In production that table isn't
published, so the query raised `UndefinedTableError` and the endpoint returned 404 for every `news_story` row.

The fix adds `_NEWS_DETAIL_FROM_STORY_NO_LOCAL_SQL`, the same select with `NULL::text AS archive_url, NULL::text AS author`
and no join to `place_local_news`. `get_news_detail` now tries three queries in order:

1. The full story query.
2. On `UndefinedTableError`, the no-local story query.
3. On a second `UndefinedTableError`, the existing `place_local_news` fallback.

If the third also raises, `row` is `None` and the endpoint answers 404.

The change touches `api/routes/news.py`, `tests/test_api_news.py` and one data-sources doc page. It is small, and it
reads only public tables.

## Rubric

| Check | Result |
|---|---|
| Secrets scan | None. No keys, DSNs, tokens or cookies in the diff. |
| Fabricated data | None. `archive_url` and `author` come back as `NULL`, which is an explicit "unavailable". Nothing is invented, and the citation list simply omits the archive entry. |
| Personal data / privacy | No new fields, no new logging. The fallback selects the same story columns as the primary query. |
| Neutrality / content safety | No copy changes. The gates still run (see "Do the #5298 gates survive?" below). |
| Destructive / bulky | None. Read-only `SELECT`; no data or table changes. |
| Issue first / branch / commit | Branch `fix/5309-…` matches the convention. The single commit is Conventional (`fix(api): …`). |
| Docs with the change | `web_docs/docs/data-sources/internet-archive-local-news.md` is updated in the same PR. |
| Python location | Edits an existing API route and adds nothing to `scripts/`. |
| Telemetry / logging | Unchanged. The outer `logger.exception` still covers real failures. |

### Does asyncpg abort a transaction here?

No.

- `conn.fetchrow(...)` runs inside `pool.acquire()` and there is no `conn.transaction()` in `news.py` or `database.py`.
- Each statement therefore runs in its own implicit transaction. A failed statement leaves the connection usable, so
  the follow-up queries on the same `conn` are valid.
- Inside an explicit transaction, the retry would fail with `InFailedSQLTransactionError` (PostgreSQL's "current
  transaction is aborted"). Nobody can add one by accident without that surfacing here, but the code and tests don't
  say so (see Nit 1).
- `ensure_place_names(conn, …)` also runs on the same connection afterwards and is unaffected.

### Do the #5298 privacy gates survive the fallback?

Yes.

- The gates are not part of the SQL. They run after the DB block: `if row is None or not apply_gates([dict(row)])[0]: 404`.
  Every row source (primary, no-local, `place_local_news`) passes through that one check.
- `apply_gates` checks school-topic slugs, http(s)-only links and `passes_name_gate`. The fallback row carries
  `title`, `url`, `topic_slug`, `state_code` and `jurisdiction_name`, which are exactly the fields those gates read.
- `test_detail_fallback_without_place_local_news_still_runs_gates` exercises this: a private-name headline returns 404
  through the fallback path.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### 🔵 Nits

1. **The test fake can't catch a transaction-abort regression.** `_NoLocalDetailConn` raises per call and has no
   transaction semantics. The no-abort property rests on there being no explicit transaction in the route, and no test
   pins that. A one-line code comment ("autocommit per statement; don't wrap these in `conn.transaction()`") would
   record it.
2. **The assertion `assert any("place_local_news" not in sql for sql, _ in conn.calls)` is weak.** It passes on
   any call that doesn't mention the table. Prefer `conn.calls[-1][0] is _NEWS_DETAIL_FROM_STORY_NO_LOCAL_SQL`, or
   assert on the exact call sequence (full query, then fallback).
3. **A wasted query when `news_story` itself is missing.** `UndefinedTableError` can't say which relation is missing,
   so the no-local query is retried against the same missing table. This is harmless: one extra failed statement, and
   the answer is still 404. It could be narrowed by checking `exc.message` for `place_local_news`.
4. **The gate test (`test_detail_fallback_…_runs_gates`) checks only the name gate.** The school-topic and non-http
   gates are covered by the existing parametrised test, but not through the `_NoLocalDetailConn` path. Adding one
   parametrised case there would cover all three gates on the fallback.
5. **Duplicated column list.** The no-local query copies the primary's select list, so the two can drift. A shared
   prefix constant would stop that. Not worth blocking.

## Tests

- **Added:**
  - `test_detail_serves_news_story_when_place_local_news_is_missing`: 200, `archive_url` and `author` null, a single
    "source" citation.
  - `test_detail_fallback_without_place_local_news_still_runs_gates`: 404 for a private-name headline.
  - `test_detail_returns_404_when_both_tables_are_missing`: 404 when neither table exists.
- **Not run by me.** This was a read-only review; I did not execute pytest. Per `AGENTS.md`, CI runs the full suite,
  and the author should run `flock /tmp/open-navigator-tests.lock nice -n 10 pytest tests/test_api_news.py`.
  Required CI checks on the latest commit should be read before merge.
- **Coverage gap:** no test against a real Postgres, so the autocommit behaviour is argued from the code rather than
  proven by a test (Nit 1).

## Verdict

**approve-with-nits.** The fix is minimal and correct for the stated failure. Without an explicit transaction, asyncpg
doesn't poison the connection after `UndefinedTableError`. The #5298 gates run on every row source because they sit
after the DB block. The diff has no secrets, fabricated data, PII or destructive changes. The nits are optional
polish. Merge once required CI is green and the PR body says `Closes #5309`.
