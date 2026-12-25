---
pr: 5324
issue: 5306
branch: fix/5306-topic-quotes-content-safety
title: "fix(api): exclude unsafe text from meetings-by-place topic quotes"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

# PR #5324 review: unsafe text left out of topic quotes (#5306)

## Summary

`GET /api/topics/{topic}/meetings-by-place` serves transcript quotes and minutes/agenda quotes from third-party
sources. This PR adds the shared content-safety test from `api/content_safety.py` (#5252) to that route in two layers.

1. **SQL.** `safe_sql(...)` is added to the `WHERE` of all four queries: the data-center query, the curated topic
   query, its name-match fallback, and the documents query.
2. **Python.** After rows are shaped, `is_unsafe(snippet, meeting_title)` drops any item the SQL missed. The totals are
   then reduced by the number dropped.

The diff touches `api/routes/topics.py` (+20/-3) and `tests/test_api_topic_meetings_by_place.py` (+58). It adds no
new terms, endpoints or columns. No docs change, and none is needed because the contract is unchanged.

## Rubric

| Check | Result |
|---|---|
| Secrets | None. No keys, DSNs, tokens or cookies in the diff. |
| Fabricated data | None. Counts come from the query, and the Python adjustment only subtracts rows actually dropped. |
| Personal data / privacy | No new fields or enrichment. `redact_response` still runs last over `snippet` and `meeting_title`, so name shortening is unchanged. |
| Nonprofit and neutral | No new user-facing words. Not applicable. |
| Content safety (AGENTS.md) | Meets the rule. It adds a filter on a third-party text path, with tests that unsafe items are excluded. It removes no existing filter. `not_student_event` is kept next to the new clause in every query. |
| Destructive / infra | Read-only SQL and API code. Nothing destructive. |
| Conventions | The branch name `fix/5306-...` follows the format. The title is a Conventional Commit. The change lives in `api/`, and nothing is added to `scripts/`. |

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

1. **The totals can be subtracted twice (`api/routes/topics.py`, around lines 2976-2993).**
   - `safe_sql` already runs inside the queries, so `count(*) OVER ()` (`total_meetings`, `total_documents`) is computed
     over rows that passed the filter. The Python step then subtracts `dropped_meetings` and `dropped_docs` from totals
     that never counted those rows.
   - In production the two filters should agree, so the drop count is normally 0 and the double subtraction doesn't
     show. The tests miss this because `_Conn` ignores the SQL and returns unsafe rows with `total_meetings=3`.
   - A mismatch can still happen: Python `\b` and Postgres `\y` differ at some Unicode edges, and the Python test sees
     the shaped snippet (which may carry `<mark>` tags) rather than the raw column.
   - When a mismatch does happen, the total becomes too low, and it is wrong in the opposite direction from the
     original bug.
   - The Python layer is also cut off at the page (`LIMIT`/`limit`). It cannot count dropped rows beyond the page, and
     it does not backfill the page, so a page can come back short while more rows exist.
   - Suggestion: treat the Python pass as a final safety net that never adjusts the totals, because the SQL total is
     the authority. Or keep the adjustment and log a `logger.warning` when `dropped_*` is above 0, so any SQL/Python
     disagreement shows up. If the totals stay adjusted, say in a comment that this is an approximation.
   - Per "Our numbers always match" (#5103), the same count should come from one source. The current design has two
     sources that agree only by luck.

2. **No test runs the SQL.** The new tests check that the string `"sexually explicit"` appears in the SQL, and the Python
   fallback filters fake rows. Nothing runs the generated predicate against Postgres, so a typo in a column alias or a
   regex that Postgres rejects would pass. A small test with real Postgres (a `SELECT` over a `VALUES` list), or a
   check that the pattern matches the same strings in `re` and in Postgres, would close the gap. Without one, this
   remains unverified. I checked statically that the referenced aliases are valid (see Tests).

### 🔵 Nits

- **Over-blocking on legitimate civic topics.**
  - "Adult entertainment zoning permit", payday-loan rules, online casino or gambling hearings and `xxx` placeholders
    are all ordinary agenda items.
  - Dropping them from topic quotes follows "when in doubt, leave it out", so it is acceptable here. The topic pages
    will silently lose these meetings, though, and the PR body should say so.
  - The test even uses "Adult entertainment zoning permit" as an example of unsafe content. Consider recording the
    trade-off in the content-safety doc, or opening an `action-item` for a narrower rule for titles.
- **Redundant work on unsafe rows.** `said_meeting_urls`, `place_meeting_speakers` and `openpublica_recordings` still run
  on rows the Python pass later discards. Only a nit, since the SQL should remove nearly all of them.
- **Comment wording.** "defense-in-depth ... in addition to SQL" is accurate. Add a pointer to #5252 and a note on how
  the totals are meant to behave, which also covers finding 1.
- **A one-line test for `include_documents` with unsafe meeting rows.** The doc-total adjustment is tested. The case
  where only the meeting side is unsafe and `document_total` must stay unchanged is not.

## Tests

The new tests cover four cases.

- Unsafe snippet and unsafe title excluded, safe row kept.
- Unsafe document quote excluded, with `document_total` adjusted.
- The data-center path filters in SQL and in Python.
- The name-fallback SQL contains the filter.

I did not run them. The repo rule is to run only the changed files, and the harness for this review is read-only. They
pass `get`/`_Conn` fixtures that mock the pool, so the tests exercise the Python filter and the presence of the SQL
fragment, not Postgres behaviour. To run them before merging:
`flock /tmp/open-navigator-tests.lock nice -n 10 pytest tests/test_api_topic_meetings_by_place.py`.

Static checks on the SQL and regex:

- **Valid Postgres.** `UNSAFE_PG_PATTERN` uses `\y`, `\w*`, groups, alternation and `?`, all valid in Postgres ARE
  (advanced regular expression) syntax. Because it is a raw string and Postgres's default
  `standard_conforming_strings=on`, the backslashes pass through unchanged inside `'...'`. The pattern has no single
  quotes, `$` or `%`, so it cannot break the literal or collide with asyncpg `$n` placeholders.
- **Not injectable.** `safe_sql` interpolates only hard-coded column names, never request input.
- **NULL-safe.** Every column is wrapped in `coalesce(..., '')`, and the concatenation is parenthesized before `!~*`, so
  there is no operator-precedence problem.
- **Columns exist.** All referenced columns are already selected by the same queries: `m.meeting_title` and `m.evidence`,
  `l.event_title` and `l.evidence_passage`, `d.meeting_title` and `td.evidence_passage`. In the documents query,
  `d` is a LEFT JOIN, so `coalesce` correctly treats a missing title as empty.
- **Data-center query ordering.** The filter runs before `DISTINCT ON (video_id)`, so an unsafe first passage is
  replaced by the next safe passage rather than hiding the whole meeting. This is better than filtering afterwards.
- **Sort and limit.** `_place_item_sort_key` and `items[:limit]` behave as before on the safe subset.

## Verdict

**approve-with-nits.** The change meets the content-safety rule, has no secret, fabricated-data, PII or destructive
issue, and the SQL is valid and not injectable. The one real concern is finding 1: the total can be reduced a second
time by the Python pass, and the tests mask it. That should be fixed or documented, and it does not block the merge.
Required CI must be green before the PR merges under the standing rule.

## Follow-up applied
- Added `logger.warning(...)` in `api/routes/topics.py` when Python content safety drops rows after SQL `safe_sql()`.
