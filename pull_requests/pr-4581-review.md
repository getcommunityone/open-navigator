---
pr: 4581
branch: fix/4567-counts-search-neutral-names
title: "fix(counts): one topic count, a real disputed rule, per-tab search totals and neutral topic names (#4567)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: subagent (general-purpose, api + frontend briefs) and coordinator (Claude Code cloud session)
verdict: approve-with-nits
---

# PR Review: fix(counts): one topic count, a real disputed rule, per-tab search totals and neutral topic names (#4567)

## Summary

A topic now shows one meeting count everywhere (from `topic_meeting_year`, summed in one grouped pass), "disputed"
has a real rule (past two years, a split vote or at least two views, closest split first), the search headline counts
the active tab, `/stories` lists live topics first, and loaded topic names are replaced by neutral ones ("Firearms").
Every "Done when" line of #4567 is met. The review found two should-fix items; both are fixed on this branch with
tests. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 52 (+632 / -169, excluding this review file and the generated `api.types.ts`)
- Areas touched: api, web_app, web_docs
- Commits:
  - 525af7b fix(counts): one topic count, a real disputed rule, per-tab search totals and neutral topic names
  - 42bf1cd Merge remote-tracking branch 'origin/main' (branch was behind)
  - fix(counts): topics list falls back to browse counts without topic_meeting_year; cards say Disputed only on that sort (#4567)
- Range reviewed: `origin/main..fix/4567-counts-search-neutral-names`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass on 525af7b; re-run on the new head |
| Documentation Build | pass on 525af7b; re-run on the new head |
| Backend Tests | pass on 525af7b; re-run on the new head |
| API Types | pass on 525af7b; re-run on the new head |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The new lens card text is the real first omission or correction detail; a
  row with none builds no card.
- Personal data / privacy: clean. The new `description` passes through `redact_response(SNIPPET_FIELDS)` and renders
  with `highlightSnippet`, not `dangerouslySetInnerHTML`.
- Nonprofit and neutral: improved. "heated", "Opposing views", "Gun control" and "Minutes that differ from the video"
  are gone; the firearms titles name both sides in the same words.
- Destructive or bulky data changes: none.

## Strengths

- One count per topic, from the same source as the caption facts and the maps.
- The grouped CTE replaces a per-topic correlated subquery that took 7.6 s live.
- The disputed rule is written down, shown on the list, and tested.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking) — both fixed on this branch

1. `web_app/src/components/DecisionCardList.tsx`: every card rendered `CONTESTED_LENS`, so each showed a
   "🔥 Disputed decisions" badge. With topic, cause, question and meeting lists now opening on Recent, unanimous votes
   were tagged disputed by default. Fixed: `decisionCardLens(sort)` shows that badge only on the disputed sort and a
   plain "Decision" badge (`DECISION_LENS`) otherwise; test in `DecisionCardList.test.tsx`.
2. `api/routes/topics.py`: the new `tmy` CTE runs on every call, so a database without `topic_meeting_year` turned
   Browse Topics, the home tiles and `/stories` into a 503, while the topic maps fall back
   (`_fetch_topic_state_counts`). Fixed: on a `PostgresError` the list re-runs with an empty `tmy`, so every count
   comes from the browse marts as before; test `test_topic_list_falls_back_to_browse_counts_without_topic_meeting_year`.

### 🔵 Nits / suggestions (Minor)

- The home "Disputed decisions" lens (`api/routes/lenses.py`, `conflict > 0`, no date limit) still means something
  different from the list's new rule. The issue's "Done when" covers only `sort=contested`.
- Stale doc comments still say "Mentions gun control" (`web_app/src/utils/topicPositions.ts`,
  `components/stance/QuoteCard.tsx`); the text shown comes from `subject` and is right.
- The search headline says "N organizations" while the tab may be narrowed ("Places of worship"); the count is right,
  the noun is generic.
- `tests/test_api_topics.py`: the new test uses `dict(...)` like its neighbours (ruff C408).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4567-…`, `Closes #4567`, issue has the four parts |
| Conventional Commits | Yes | co-author trailer present |
| No fabricated data | Yes | |
| Trends are shares | Yes | counts here are sizes and rankings, not trends |
| Match evidence on filtered tiles | Yes | `highlightSnippet` |
| Telemetry | Yes | the fallback sets `topics.fallback` on the span |
| Docs | Yes | governing pages updated |
| Tests | Yes | every behaviour change has a test |

## Test Coverage

Run locally: `pytest` on `test_api_topics.py`, `test_api_decision_browse_contested.py`,
`test_api_lenses_money_unavailable.py`, `test_api_lenses_neutral_4440.py`, `test_seo.py` (105 passed, Python 3.11 with
CI's dependencies); `npx tsc --noEmit` clean; full `npx vitest run` in `web_app` (469 files, 3,715 tests passed).

## Verdict

approve-with-nits. Both should-fix items are fixed on the branch; merge once the required checks pass on the new head.
