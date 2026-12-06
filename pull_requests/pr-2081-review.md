---
pr: 2081
branch: fix/2030-exclude-student-event-videos
title: "fix(privacy): exclude student-event videos from outcome/timeline lists and count marts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: research subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: fix(privacy): exclude student-event videos from outcome/timeline lists and count marts

## Summary

This PR closes the three remaining follow-ups from #2021 tracked in #2030: (1) filtering student-event recordings out of outcome example lists (`api/routes/topic_outcomes.py`) and timeline milestones/data-center counts (`api/routes/topic_timeline.py`) via an extended `not_student_event(alias, col="event_title")` helper, (2) anti-joining `student_event_video` in the precomputed count marts (`topic_meeting_year`, protected incremental `topic_place_meeting`, and `int_browse_entity_transcripts` feeding all four browse count marts), and (3) documenting the prod sync decision (keep `student_event_video` warehouse-only) on #2030 and in `web_docs/docs/development/privacy-and-data-ethics.md`.

The SQL is sound, NULL-title-safe, preserves `topic_place_meeting`'s `is_incremental()` append guard, introduces no cycles across the 421-model dbt DAG, keeps all 135 ODCS contracts valid, and is backed by both unit tests and a real Postgres `@pytest.mark.db` integration test (expanded on branch to also prove `LIMIT 3` backfill, `NULL`-title/unlinked lean retention, and `is_incremental=True` on `topic_place_meeting.sql`). Verdict is **approve-with-nits**.

## Scope of Change

- Files changed: 10 (+404 / -30, excluding `pull_requests/pr-2081-review.md`)
- Areas touched: `api`, `dbt_project`, `tests`, `web_docs`
- Commits:
  - `f54fa396` fix(privacy): exclude student-event videos from outcome/timeline lists and count marts
  - `d1877e9a` docs(pr-2081): auto-write rubric review [skip review]
  - follow-up commit expanding DB test assertions (Nit #1) and updating this review
- Range reviewed: `origin/main..HEAD` (excluding `pull_requests/pr-2081-review.md`)

## CI Status

| Check | Status |
|---|---|
| PR conventions (linked issue) | pass (re-verify on final head) |
| Frontend Build (TypeScript + Vite) | pass (re-verify on final head) |
| Documentation Build (Docusaurus) | pass (re-verify on final head) |
| Detect Docker-relevant changes | pass (re-verify on final head) |
| Write pull_requests/pr-N-review.md | pass |
| Backend Tests (Python) | re-verify on final head (verified locally with `REQUIRE_DB_TESTS=1`) |
| API Types (OpenAPI -> TypeScript) | re-verify on final head |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean — no API keys, passwords, tokens, credentialed URLs, or `.env`/cookie material in the diff.
- **Fabricated data in a served path:** clean — no hard-coded counts or placeholder values in `api/`; synthetic fixtures exist only inside `tests/`.
- **Personal data & privacy/data ethics (`AGENTS.md`, #1080):** clean — strengthens the "Minors and students" rule from #2021. No private person is enriched, no sensitive trait is tied to an individual, no minor is named or quoted, and no scraping or contact code is touched.
- **Destructive or bulky data changes:** clean — no deletions under `data/cache/`, no raw/bulky files committed, and no warehouse mutations outside dbt. Protected table `topic_place_meeting` keeps its `is_incremental()` append guard (`l.topic_id not in (select distinct topic_id from {{ this }})`).

## Strengths

- **Correct `NOT EXISTS` before `LIMIT` in `api/routes/topic_outcomes.py:237-278`:** Filtering student-event videos inside the `top` CTE before `LIMIT {EXAMPLES}` ensures a student-event recording cannot consume one of the three example slots (nor appear with a `NULL` title if filtered only in the `LATERAL` lookup). For `dc=True`, switching `_examples_sql` from `topic_transcript_link` to `data_center_meeting_mention` also aligns title/URL lookups with the data-center mart.
- **NULL-title and `LEFT JOIN` safety:** Because `student_event_sql_predicate` wraps the title in `coalesce(..., '')`, `not_student_event(...)` is strictly two-valued (`TRUE`/`FALSE`, never `NULL`). Consequently, `NOT ({student_ok})` inside `NOT EXISTS` has no SQL three-valued logic trap, and `not_student_event("t", ...)` in the outer `WHERE` of `api/routes/topic_timeline.py:234,250` does not turn the `LEFT JOIN LATERAL` into an `INNER JOIN` when `t` has no row or a `NULL` title.
- **Single-point browse filtering & clean dbt DAG:** Filtering `student_event_video` via `WHERE NOT EXISTS` once on the `unioned` CTE in `dbt_project/models/intermediate/int_browse_entity_transcripts.sql:194-198` cleanly covers all 4 downstream browse marts with zero DAG cycles (421 models verified).
- **Clear prod sync decision and matching docs:** Both #2030 and `web_docs/docs/development/privacy-and-data-ethics.md` record the rationale for keeping `student_event_video` warehouse-only.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **Fixed on branch:** `tests/db/test_student_event_exclusions_2030.py` — expanded to seed a 4th unlinked (`NULL`-title) valid meeting proving `LIMIT 3` backfill and `NULL`-title retention in both `_examples_sql` and `milestones_sql`, plus rendering `topic_place_meeting.sql` with `is_incremental=True` to verify existing topics are preserved while newly added topics exclude `student_event_video`.
2. `api/routes/topic_outcomes.py:215-225` — `public_counts_sql` and `_action_counts_sql` continue reading lean marts directly to stay aligned with `topic_caption_facts` (#1705) and #2030's scope ("outcome and timeline lists").
3. `dbt_project/models/marts/topic_place_meeting.sql:29-36` — incremental append strategy keeps existing topics untouched while filtering newly placed topics, honoring the protected-table constraint ("incremental or guarded rebuild, never a rebuild from scratch").
4. `tests/test_api_topic_outcomes.py:217-225` — pre-existing live test `test_live_counts_match_marts` queries unfiltered tables (pre-existing from #2021).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/2030-exclude-student-event-videos`, PR says `Closes #2030`, issue #2030 has all 4 parts plus prod sync decision comment |
| Conventional Commits | Yes | `fix(privacy): ...` with `Co-authored-by:` trailer |
| No fabricated data | Yes | Clean scan |
| New Python in `packages/` | Yes | No new files in `scripts/`; changes are in `api/` and `tests/` |
| dbt for transformations | Yes | Count mart anti-joins live in dbt; 0 cycles across 421 models |
| Naming | Yes | No new column or model names (`Contract: No new names`) |
| Keys | Yes | Existing PKs/FKs unchanged; `python -m models.odcs --check` reports 135 ODCS v3.1.0 contracts valid |
| Calendar years | Yes | `meeting_year` stays integer in `topic_meeting_year`; timeline routes serialize years as strings |
| Scope label matches filter | n/a | No scope/URL parameter changes |
| Match evidence on filtered tiles | Yes | `_MEETINGS_DC_EX_SQL` preserves `k.evidence LIKE '%<mark>%'` |
| Docs | Yes | `web_docs/docs/development/privacy-and-data-ethics.md` updated in the same PR with #2030 changes and prod sync decision |
| Telemetry and logging | Yes | Existing OpenTelemetry spans and `loguru` logging intact |
| Tests | Yes | Unit tests + CI-enforced `@pytest.mark.db` Postgres test |
| Shared libraries | n/a | `packages/` unchanged |

## Test Coverage

- `ruff check api/student_events.py tests/db/test_student_event_exclusions_2030.py`: All checks passed
- `REQUIRE_DB_TESTS=1 pytest -v tests/test_api_topic_outcomes.py tests/test_api_topic_timeline.py tests/test_student_passages.py tests/db/test_student_event_exclusions_2030.py`: 41 passed, 4 skipped (live)
- `dbt compile --no-partial-parse --select topic_meeting_year topic_place_meeting int_browse_entity_transcripts`: compiled cleanly
- `python -m models.odcs --check`: 135 ODCS v3.1.0 contracts and ODPS v1.0.0 data products valid

## Verdict

**approve-with-nits** — All requirements of #2030 are met cleanly with no blocking or important defects. Ready to squash-merge once all required CI checks are green on the final head commit.
