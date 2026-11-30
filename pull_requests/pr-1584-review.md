---
pr: 1584
branch: fix/1572-skip-report-placeholders
title: "fix(llm): skip report placeholders when backfilling timestamps"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: Codex and LLM package reviewer
verdict: approve
---

# PR Review: Report placeholder stamps

## Summary

The report backfill verifies that a file contains a report before using its timestamp. Analysis timestamps still come from the analysis files. An older completed report remains eligible when the newest candidate is a placeholder.

## Scope of Change

Three files added or changed for the collector, tests and batch failure guide. The review covers the issue branch against main.

## CI Status

Required checks must pass on the final head before merge.

## Scans

Secrets, fabricated served data, personal data and destructive changes are clean. Backfill collection only reads cache files.

## Findings

No blocking findings. The existing monotonic SQL update remains in place.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first and branch convention | Yes | Closes #1572. |
| Data and privacy | Yes | No new status columns or personal data. |
| Docs | Yes | Batch failure reasons guide records the behavior. |
| Tests | Yes | Both regressions failed on the original collector. Eight focused tests passed with the fix. |

## Verdict

Approve after required checks pass.
