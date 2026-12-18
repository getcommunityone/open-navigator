---
pr: 4585
branch: fix/4566-neutral-story-wording
title: "fix(stories): neutral, complete wording on the data center story, rankings and alerts (#4566)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 3f8c2172627723ceaf9ca10d9e8c1cb8efad603f
verdict: approve-with-nits
---

# PR Review: neutral, complete wording on the data center story

## Summary

The PR moves the data center story, the rankings and the alerts to neutral verbs (#4493) and makes each figure complete
(for and against from the same set). An independent review found two blocking problems, and both are fixed in 6dc25ab:

1. **S-ranges was not shipped.** `web_app/src/utils/storySummary.ts` still pushed `16–2` with the label
   "votes cast by officials, for–against", although the PR body and `story-captions.md` said it was done. Fixed: the
   phone stat now reads "8 for, 1 against" with the label "votes cast by officials". `storySummary.test.ts` expects the
   new value and label and asserts no value matches a digit–dash–digit range. The stat tile (`.story-summary li b`,
   24px, grid of `minmax(0, 1fr)` columns) wraps at spaces, so the longer value wraps on a narrow phone rather than
   overflowing.
2. **Hero point 1 could claim the audit-only for count.** With no topic readings (loading, failed, or not on the v4
   reading), `storyHeroPoints` passed `lean_totals` / `scope_lean_totals` through unchanged, whose `public_for_meetings`
   is Jev's "mostly supported" set that the API documents as never used in a claim. Fixed: without readings both the
   national and the place lean set `public_for_meetings: null`, so the for clause is left out. A new test gives 77
   (national) and 66 (place) in the older set and checks neither appears and no ", and" clause is added.

Also applied from the nits: hero point 3 and `web_docs/docs/guides/data-stories.md` now say officials were "mostly"
for data centers, matching the `officials mostly supportive` flag and the (b) caption basis. The PR body has a
"Review fixes" paragraph naming this commit.

## Checks

- vitest, every test file that references the changed modules or the changed wording (37 files): 689 passed, 0 failed
  (`/tmp/claude-1000/s/916937137211/scratchpad/vitest-stories-words-wide.json`).
- Focused run (heroPoints, storySummary, clauses.handCount, storyCaptionLeanGate, mapNoStoryDrill): 53 passed, 0 failed.
- `tsc --noEmit -p .` in `web_app`: exit 0.
- From the independent review, unchanged by this commit: `pytest tests/test_api_data_center_concerns.py` 9 passed;
  `ruff check` on `api/routes/data_centers.py` and its test, no new findings (11, all on main); all required GitHub
  checks passed on the previous head.
- Remote branch head equals the local HEAD after the push (`git ls-remote`).

## Rules

- **Neutrality and plain words (#4493):** served strings use neutral verbs (spoke for, spoke against, voted); no verdict
  for a whole place in the changed lines. "Officials were mostly for data centers and most public speakers against"
  matches the flag's definition (public mostly opposed AND officials mostly supportive).
- **No fabricated data:** a missing for count leaves the clause out; it is never filled with 0 or with the older,
  unreliable set. Votes show only when both recorded counts exist.
- **Privacy:** no names, addresses or personal data are touched.
- **Docs:** `web_docs/docs/development/story-captions.md` records the "16 for, 2 against" decision, which the code now
  matches; `web_docs/docs/guides/data-stories.md` updated for the "mostly" wording.

## Nits

- Several map keys, table headers and aria-labels (StoryStatesMap, StoryCountyMap, the chartInsight title, the
  PositionsSummary DrillValue label) read "officials were for it and most public speakers against" with no noun for
  "it" nearby. Where the topic is in hand, name it.
- `positionsScreen.ts:42` ("…to say which way ${placeWord} leans") and `storyCaption.ts:1239` keep the
  verdict-for-a-place form this PR removed from questionReads. Out of this cluster; take it in the next wording pass.
- BrowseAllTopics says "In N of M ranked places, most speakers spoke against it", but `places_leaning_*` in the rankings
  API uses the shrunk share only, so the words can be untrue where raw and shrunk shares disagree. Also requiring
  `against_share > 0.5` in the API would make both surfaces agree (acknowledged in the PR body).
- `SIDES_TITLE.council` is "How officials voted on data centers", but when point 1 falls back to a hand count of
  speakers under `who='council'` the title and line describe different groups (predates this PR).
- The regenerated `api.types.ts` drops an unrelated `thumbnail_url` description (disclosed in the PR body); harmless churn.
- The CI-written `pull_requests/pr-4585-review.md` (e739f25) is a heuristic stub; this review supersedes it.

## Merge with main (2026-12-18)
main renamed the guns topic to "firearms" (#4581). Merged with this branch's sided sentence, it read "officials were mostly for firearms", which reverses the record. The guns copy now names the "Favor gun limits" side: "officials were mostly for local limits on firearms while most public speakers were against them". vitest on every storyCaption importer: 253 passed, 0 failed.
