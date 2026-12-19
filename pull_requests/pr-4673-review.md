---
pr: 4673
branch: fix/3064-home-quote-role-display
title: "fix(home): pass speaker_role through when speaker name is absent"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: research subagent (read-only)
verdict: approve-with-nits
---

# PR Review: fix(home): pass speaker_role through when speaker name is absent

## Summary
Removes `m.speaker_display_name ? ... : null` gating on `role` in `HomeCandidateTopicCard.tsx`, `HomeTopicStoryCard.tsx`, and `HomeShapeMap.tsx` (3 files, +5 / -4) so `speaker_role` reaches `QuoteCard` when a role is known without a name, matching PR #4671's backend changes.

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes:** Clean.
- **Privacy and data ethics:** Clean. All three upstream queries (`_PASSAGE_SPEAKER_SQL`, `_TOPIC_PASSAGE_SPEAKER_SQL`, `_DC_PASSAGE_SPEAKER_SQL`) and `speaker_fields()` block `suppressed` speakers and truncate non-official names to `"First L."`.

## Findings
- **Blocking:** None.
- **Should fix:** None.
- **Nits:** Remaining name-gated `speaker_role` sites outside home cards (`TopicStory.tsx:387`, `stanceGame.ts:668`, `saidCards.ts:55`) left out of scope; `QuoteCard.test.tsx:328` already covers role-only in `media-meta-quote` layout.

## Verdict
**`approve-with-nits`** — Ready to merge once required CI checks are green on the latest commit.
