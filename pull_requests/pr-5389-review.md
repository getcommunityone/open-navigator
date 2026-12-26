---
pr: 5389
branch: fix/5377-tighten-pill-and-jump-matching
title: "fix(web_app): tighten pill and jump transcript matching confidence (#5377)"
author: owner
reviewed_at: 2026-12-25
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: fix(web_app): tighten pill and jump transcript matching confidence (#5377)

## Summary
Audited 40 primary real database targets (20 `EvidenceLink` pills + 20 `MeetingPlayer` jump buttons) plus 20 secondary `smart_brevity.whats_next` pills (`DecisionDetail.tsx:317`) against `public.event_documents` transcripts; the full audit table is posted on `#5377`. Primary pills and jump buttons each scored `20/20` right passages (with 2 landing 17–18s early on a word from the preceding item). Secondary `smart_brevity.whats_next` pills fell below `18/20` (~13–14/20) with 6 generic-word collisions.

The fix adds generic narrative words to `STOPWORDS` and shares `isConfidentMatch(match, keywordCount)` across both `MeetingVideoContext.tsx` and `MeetingPlayer.tsx` without changing any component props. Re-running the audit keeps `19/20` primary pills, `19/20` jump buttons, and drops all `6/6` known false positives on `smart_brevity.whats_next`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. Two primary matches (`Tgv3dKHwMmQ` pill #14 and `cwZW2iEunpM` jump #11) open 17–18s early because the 30s scoring window starts on a single keyword in the previous item. Trimming leading low-density hits could be a follow-up if readers report early starts on long items.

## Verification
- `npx vitest run src/lib/transcriptMatch.test.ts src/components/MeetingPlayer.test.tsx` → `2` files / `13` tests passed.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Fabricated data: clean (audit numbers are directly from local Postgres transcripts; uncertain pills/jumps are hidden rather than guessing a timestamp).
- Privacy / nonprofit neutrality: clean.

## Verdict
approve-with-nits.
