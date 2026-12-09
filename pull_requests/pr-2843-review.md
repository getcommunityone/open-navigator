---
pr: 2843
issue: 2839
verdict: approve-with-nits
---

# PR #2843 review

Reviewed against `.claude/review-rubric.md`, with a read-only reviewer (frontend specialist). Each finding below was checked against the code.

- **Issue and branch:** `fix/2839-all-questions-teal-side`, `Closes #2839`. The issue has all four parts.
- **Scans:** no secrets, no fabricated data in a served path (the stand-in counts are in the test file only), no personal data, no data changes.
- **Correctness:**
  - `ALL_QUESTIONS_TEAL_SIDE` matches every topic with a hand-set colour direction (`api/topic_readings.py` `PROPOSITION_DIRECTION` against each topic's `forMeans`). Teal is the topic's "for" side for data-centers, homelessness-and-shelters and traffic-safety. It's the "against" side for homeless-encampments, license-plate-readers (and its `flock` alias) and short-term-rentals. A test fails when a colour-merged topic is missing.
  - Every headline path goes through `pickCaption`: HomeTopicStoryCard, HomeDataStories, storyIndex, DataStory and TopicStory. `captionSubhead` reads the caption, not the facts.
  - Fixed during review: `public_against_states` counts the red side's states and has no teal twin, so a swapped answer would have named the wrong side's states in the basis (`storyCaption.ts` sentiment and wider basis). It's now dropped (null) for swapped answers, and the basis falls back to "nationwide". A test covers this.
  - The other fields don't depend on which side is which (split, silent, disagreement, position meetings). The ones that do (`votes`, `speakers`, `classifier_speakers`) come only from the data-center marts, and data centers are never swapped.
- **Verification:** `npx vitest run src/utils` (1,291 tests pass), `npx tsc --noEmit` clean, `npm run build` passes. The live local `/api/topics/flock/caption-facts` now gives "America hates Flock and license plate readers." (64 of 84 meetings against, 76%).
- **Docs:** no contract or data change. The rule is documented in the code beside the table.

## Nits
- 🟡 `pages/DataStory.tsx` calls `recordedEvidence(captionQ.data)` and `readOf(captionQ.data)` on the raw facts, outside `pickCaption`. Today that page is the data-centers story, where teal is "for" and nothing is swapped, so there's no visible effect. If DataStory ever serves a swapped topic, route those calls through `topicSidesFromColour` too.

No blocking findings.
