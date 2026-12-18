---
pr: 4480
branch: cursor/fix-1974-event-documents-drop-c8ad
title: "fix(dbt): stop proxy junk-gate from dropping real event_documents"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
---

# PR Review: fix(dbt): stop proxy junk-gate from dropping real event_documents

## Summary

Fixes #1974: `int_event_documents__source` treated every bronze video absent from `event_youtube_with_jurisdiction` as junk-gated. That proxy over-dropped real meetings when the view excluded them for other reasons (legacy jurisdiction joins before #2924). The mart now uses `int_youtube_gated_video` directly (same as `events_text_search`). Also keeps an ETS membership heal for sync deletes without a watermark bump, a stable-id unit test (#1496), and a singular assert for the four named meetings. Verdict: **approve**.

## Scope of Change

- Areas touched: dbt_project (source + singular tests) / tests/db / web_docs / ci conventions
- Root-cause fix: `junk_gated_videos` → `ref('int_youtube_gated_video')`
- Companion: `assert_event_documents_excludes_junk_and_non_us` matches the direct gate
- Regression: `assert_event_documents_keeps_1974_meetings` (absolute, suiteone-style)
- Secondary: ETS incremental `OR NOT EXISTS` heal + docs

## CI Status

| Check | Status |
|---|---|
| Required checks | re-run after proxy-gate push |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data in served path: clean
- Personal data / privacy ethics: clean
- Nonprofit / neutral: clean
- Destructive or bulky data changes: clean (no warehouse rebuild in this PR)

## Strengths

- Direct gate matches `events_text_search` and closes the false-junk path proven by the investigation.
- Assert that previously mirrored the proxy would have missed #1974; it now mirrors the real gate.
- Named-meeting singular test fails the nightly before Neon publish if those rows disappear again.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- ETS heal widens the incremental candidate set; watch the first nightly runtime after merge.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #1974 |
| Conventional Commits | yes | |
| dbt for transformations | yes | |
| Docs with the change | yes | `incremental-nightly-build.md` |
| Tests | yes | singular + unit + junk assert aligned |

## Verdict

**approve** — when required CI is green, try `gh pr merge --squash --admin` once; if App APPROVE is required, report token-blocked READY.
