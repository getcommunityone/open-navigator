---
pr: 2048
branch: fix/1998-event-policy-decision-future-date
issue: 1998
verdict: approve
reviewer: Antigravity (research subagent rubric review)
date: 2026-12-06
---

# PR #2048 Review — `fix(data): guard out-of-range event dates and assert event_policy_decision dates valid`

## Verdict
`approve` — Zero blocking findings. Both should-fix findings and all actionable nits from the read-only rubric review were addressed in this commit:
- Replaced the fixed `4-21-29` test date with a dynamic future two-digit year `(date.today().year + 3) % 100` so the test never rots.
- Filed follow-up `action-item` issue #2049 tracking the deferred rebuild of protected table `gold.event_policy_decision` once `bronze.bronze_event_youtube` finishes backfilling its 3,886 NULL `event_date` rows, and linked #2049 from the PR description.
- Added test coverage for out-of-range `published_at` fallback (`1970-01-01` → `NULL`), pre-1990 `event_date` with plausible `published_at` fallback, and implausible ISO filename prefix rejection.
- Documented the `+365d` parse-time vs `+1d` recorded-video serve-time difference in `_is_plausible_meeting_date` and updated `_plausible_iso_date` type annotations to `str | None`.

## Scope
- `dbt_project/models/marts/event_youtube_with_jurisdiction.sql`: extend `#564` guard to reject pre-1990 typo dates (`< date '1990-01-01'`) as well as future dates (`> current_date + 1`), validating `published_at::date` in `[1990-01-01, current_date + 1]`.
- `dbt_project/tests/assert_event_policy_decision_event_date_valid.sql`: singular dbt test asserting `event_policy_decision.event_date` is never `> current_date + 1` or `< date '1990-01-01'`.
- `packages/llm/src/llm/gemini/transcript_cache_paths.py`: add `_is_plausible_meeting_date` / `_plausible_iso_date` and apply them in title parsing and `resolve_meeting_event_date`.
- `tests/test_meeting_date_from_title.py` & `tests/db/test_event_policy_decision_dates_1998.py`: unit and ephemeral Postgres regression tests.

## Mandatory Scans (`.claude/review-rubric.md`)
- Secrets: Pass.
- Fabricated data in served paths: Pass.
- Personal data / privacy & data ethics: Pass.
- Destructive or bulky data changes: Pass (protected live `gold.event_policy_decision` intentionally untouched; tracked in #2049).
- Repo rules (`AGENTS.md` / `CLAUDE.md`): Pass (`Closes #1998`, follow-up #2049 filed, Conventional Commits, valid branch name).

## Verification
- `REQUIRE_DB_TESTS=1 pytest -q tests/test_meeting_date_from_title.py tests/db/test_event_policy_decision_dates_1998.py`: 21 passed.
- `ruff check tests/test_meeting_date_from_title.py tests/db/test_event_policy_decision_dates_1998.py`: All checks passed.
- `dbt compile --select event_youtube_with_jurisdiction event_policy_decision assert_event_policy_decision_event_date_valid --no-partial-parse`: succeeded.
