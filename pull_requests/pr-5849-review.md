---
pr: 5849
issue: 5743
branch: feat/5743-jev-reel-minutes
title: "feat(reels): add Jev 2-4 mention topic-minute screen and dbt gate (#5743)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: b89e74e67e0c0441e04199fa0c056410096ca888
verdict: approve-with-nits
---

## What I checked

- Read the whole diff. A second reader found eight faults, two of them blocking (the nightly list lacked the new view; the tool read two tables under the wrong schema). All eight are fixed, and a third reader tried to break each fix and could not.
- The screen against the clip rules, on every eligible 4-mention row since 2025-01-01: 15,267 rows selected, and 0 that the clip model drops for safety.
- Tests: the screening tool, the nightly order, the clip rules, and the real SQL on a throwaway Postgres all pass.
- Dry run on the local warehouse: 50 minutes selected, nothing sent.

## 🔴 Blocking

None.

## 🟡 Should fix

- The clip rules read text with double spaces, so 6 clips of today slip past a home-address rule. It was there before this change: #5952.

## Nits

- About 1.4% of the selected minutes are copies that can't become clips, so screening them wastes a little money.
- `HELD_TOPIC_IDS` is a hand copy of `reel_held_topic_ids()`. They match today.
- A failed paid call counts as nothing toward the cap.

## Privacy, safety and spending

- Merging starts no paid run and shows nothing new: the cutoff is 1.01, which no score reaches. #5743 stays open for the 200-minute check, which needs the owner's yes.
- School recordings, student events, minors, home addresses and the other safety rules are applied before anything is sent.
