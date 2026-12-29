---
pr: 5371
branch: fix/5337-decision-place-and-email-counts
title: "fix(dbt,notify): rebuild int_civic__decision_place nightly and reconcile email counts (#5337)"
author: unknown (`gh` is not installed here, so PR metadata was not read; the commit author is John Bowyer)
reviewed_at: 2026-12-25
reviewer: coordinator (no subagent; read-only review of the diff and the code it touches)
verdict: approve-with-nits
---

# PR Review: fix(dbt,notify): rebuild int_civic__decision_place nightly and reconcile email counts (#5337)

## Summary
The PR adds `int_civic__decision_place` to the nightly rebuild. It adds a singular dbt test that every scored decision has a decision-place row. It also makes the weekly email's `PlaceWeek.decision_count` fall back to the sum of the meeting lines' `decision_count` when the edition row says 0. The email part is correct and tested. It also keeps `tests/db/test_weekly_email_db.py` working, because its `weekly_edition_item` table has no `decision_count` column. The rebuild half may not fix the reported symptom. `item_interestingness` and `int_civic__item_signals`, which read the decision-place table, are not in `NIGHTLY_MODELS` (🟡 below). The docs line is accurate. Nothing blocks the merge, and the 🟡 should be fixed or answered before the issue is closed.

## Scope of Change
- Files changed: 6 (+139 / -3)
- Areas touched: dbt_project (test only), packages (core-lib, hosting), web_docs
- Commits:
  - `7ea76d753 fix(dbt,notify): rebuild int_civic__decision_place nightly and reconcile email counts (#5337)`
- Range reviewed: `f8a26349b..7ea76d753` (merge base with `origin/main`, then the branch head)

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | Not read: `gh` is not installed on this machine and the GitHub MCP server failed to connect. Read them on the PR's Checks tab before merging. |
| Local `pytest` / `ruff` | Not run. The pytest command needed an approval this non-interactive session could not give, and `ruff` is not on PATH here. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. The test fixtures use invented place IDs and counts, and they live only in tests. The email fallback uses real line values and never fills in a number.
- Personal data / privacy / neutrality: clean. Nothing here touches people, readers' addresses, candidates, religion or ballot measures.
- Destructive or bulky data changes: clean. It adds one model to the nightly list and one read-only test, and drops nothing.

## Strengths
- `NIGHTLY_MODELS` order is right. `int_civic__decision_place` sits after `meeting_video_jurisdiction`, which it reads (#3472 precedence 1). It sits before `int_weekly_edition__*`, and the new assertion in `test_topic_nightly_4582.py` pins that order.
- `int_civic__decision_place` is a plain `table` tagged `intermediate, civic, interestingness`. Neither the model nor the `intermediate` folder carries `protected_after_drop`, which the `NIGHTLY_MODELS` comment requires. `protected_after_drop` appears in `dbt_project.yml` only under the bronze block, so the "none may be tagged" rule holds.
- The `UndefinedColumnError` narrowing is tight. It matches on `type(e).__name__`, re-raises everything else, and only retries once with a column-free query. The retry covers older databases and the `tests/db` fixture.
- The `asyncpg.Record` vs `dict` handling is correct. `"decision_count" in r.keys()` works for both, and the test with a row that lacks the key covers it. `load_place_weeks` runs on its own `editions` connection (`weekly_email.py:539`), outside the send transaction. A failed first query therefore cannot abort a surrounding transaction.
- The docs paragraph in `weekly-edition-design.md` matches the code.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **The nightly rebuild may not refresh what the edition and email read** (`packages/hosting/src/hosting/topic_nightly.py:73`).
   - `int_weekly_edition__source` reads `item_interestingness` (`int_weekly_edition__source.sql:60,147`).
   - `item_interestingness` gets its `jurisdiction_id` through `int_civic__item_signals`, which left-joins `int_civic__decision_place` (`int_civic__item_signals.sql:69-71,328`).
   - Neither `item_interestingness` nor `int_civic__item_signals` is in `NIGHTLY_MODELS`. Rebuilding only the decision-place table therefore leaves the rows with `jurisdiction_id = NULL` in place until something else rebuilds those two models.
   - I did not find another nightly path that rebuilds them, and I did not search every cron job. If the analysis pipeline already rebuilds them, say so in the issue. If not, add `int_civic__item_signals` and `item_interestingness` after the new entry, or the "Done when" is not met.
   - The email fallback hides part of the symptom. The web page and the email still read the same stale marts.

### 🔵 Nits / suggestions (Minor)
1. **The singular test can pass while the bug exists** (`dbt_project/tests/assert_item_interestingness_in_decision_place.sql`). `item_interestingness` is built from the decision-place table, so every scored decision already has a row there. The test fails only if a rebuild removes rows the scored table still holds. It does not catch the case in the header comment (a stale decision-place table missing newly analysed decisions). A check of `event_decision` against `int_civic__decision_place` would. Also, `--select` with `NIGHTLY_MODELS` pulls this test in, because it reads a selected model. It compares against `item_interestingness`, which the job does not rebuild, so it can fail on drift unrelated to the model that was just rebuilt. Consider adding it to `TOPICS_EXCLUDED_TESTS` or fixing the comparison.
2. **The `decision_count` fallback duplicates `ThisWeek.tsx` `countsLine`** (`editions.py:169-175`). Per the "Our numbers always match" rule (#5103), one shared source is better. Fixing the edition row's own count in dbt (`weekly_edition`) would be the fix. The email fallback is fine as a guard once that lands.
3. **Test gap.** Nothing exercises `load_place_weeks` retrying after an `UndefinedColumnError`. `tests/db/test_weekly_email_db.py` covers it only if it runs in CI against a database. A small fake-connection unit test would pin the narrowing: a different exception type must re-raise.
4. **Test strictness.** `test_dbt_singular_test_checks_item_interestingness_in_decision_place` only asserts that the file exists and contains two names. It would pass for a broken query. Asserting the join and the `is null` clause would be stronger.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Likely | Branch `fix/5337-…` and the commit subject both name #5337. I could not read the PR body or the issue (no `gh`), so `Closes #5337` and the four issue parts are unchecked. |
| Conventional Commits | Pass | `fix(dbt,notify): …`. The commit-message trailer was not inspected. |
| No fabricated data | Pass | |
| New Python in `packages/` | Pass | Nothing added to `scripts/`. |
| dbt for transformations | Pass | No SQL logic moved into Python. The email fallback is a count reconciliation, not a transformation. |
| Naming / Keys / Calendar years | N/A | No model or column added. |
| Docs | Pass | `weekly-edition-design.md` updated in the same PR, kebab-case and existing frontmatter. |
| Telemetry and logging | Pass | The fallback is silent. A `loguru` warning when it triggers would help operators. |
| Tests | Mostly | Fallback and order are tested. The dbt test is weak (nit 1), and the retry is not tested directly (nit 3). |
| Shared libraries | Not confirmed | `core-lib` and `hosting` changed. The dependents' tests were not run here. Check CI. |

## Test Coverage
- Added `packages/core-lib/tests/test_notify_editions_decision_fallback_5337.py`. It checks `LINES_SQL` selects `decision_count`, the fallback sum (33 for six meeting lines), that a non-zero edition count is kept, and that a missing key falls back to 0.
- Added an order assertion in `test_topic_nightly_4582.py`.
- Not run locally: `pytest` and `ruff` could not be run in this session. `dbt ls --select int_civic__decision_place+` was not run either, because the warehouse was not checked. Run them before merging: `test_notify_editions_decision_fallback_5337.py`, `test_weekly_email.py`, `tests/db/test_weekly_email_db.py` and `test_topic_nightly_4582.py`.

## Verdict
approve-with-nits. Merge once CI is green on the head commit. First answer or fix the 🟡 finding, because it decides whether the rebuild fixes the symptom. If `item_interestingness` and `int_civic__item_signals` are not rebuilt elsewhere, add them after `int_civic__decision_place` in `NIGHTLY_MODELS`, or keep #5337 open. The nits go in this file, not in new issues.
