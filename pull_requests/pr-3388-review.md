---
pr: 3388
branch: fix/3381-event-documents-follow-override
title: "fix(dbt): a reviewed YouTube attribution wins over a LocalView event's place in event_documents (#3381)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator (open-navigator-ba), against .claude/review-rubric.md
verdict: approve-with-nits
---

# PR Review: fix(dbt): a reviewed YouTube attribution wins over a LocalView event's place in event_documents (#3381)

## Summary
The hand-reviewed YouTube attribution now wins over a LocalView event's place in `event_documents`, in two halves that
need each other:
- **Model**: new transcripts take the override's place in `int_event_documents__source`.
- **Repair**: the patch now covers transcripts that have an event, which fixes the existing rows.

`event_documents` is incremental, so the model change alone wouldn't touch rows already built. 6,216 transcripts were
corrected locally, and a new singular test guards the rule.

## Rubric checks
- **Issue and branch**: `fix/3381-…`, `Closes #3381`; the issue has its four parts.
- **Data standards**: the transformation stays in dbt. No new columns, no grain change; `event_documents` has no
  enforced contract, and its incremental inserts cast to the existing column types.
- **Downstream**: `dbt ls --select int_event_documents__source+` gives 87 models. Only place columns change, for
  videos with a reviewed row.
- **No fabricated data**: an override with no jurisdiction serves no place, as `event_youtube_with_jurisdiction`
  already does.
- **Destructive changes**: none in the PR. The local repair updated geo columns through the reviewed run-operation,
  dry run first, and is undone by reverting the seed rows and re-running. It avoided the `event_documents` rebuild
  that #1974 warns about.
- **Tests**: the new `assert_event_documents_follow_youtube_override` and the existing override test pass.
- **Docs**: `youtube-discovery.md` is updated in the same PR.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important)
None in this diff. The matching gap in `public.event` (6,216 LocalView events still on the old place, read by the
API's stats and event search) is filed as #3387.

### Nits
- Step 7 now also fills `city` and the type label on 4,825 transcripts already on the right place. That's harmless
  and consistent, but it makes the repair log's count look larger than the real fix.
