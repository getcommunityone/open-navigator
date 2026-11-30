---
pr: 1583
branch: fix/1574-light-analysis-error-triage
title: "fix(llm): classify light analysis errors and preserve captions"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: Codex and read-only reviewer
verdict: approve-with-nits
---

# PR Review: Analyze failures without losing transcripts

## Summary

This PR separates valid empty meeting analyses and model caveats from true failures. It groups failures in the operator UI, saves malformed model replies, retries transient transport errors and splits over-tier prompts. The restamp command checks the video identity and current warehouse state before it restores a caption or moves a file.

## Scope of Change

- LLM parsing, batch failure classification, failure drilldown UI, cache restamping and the light-analysis triage guide.
- Reviewed the topic branch against its merge base with main. No generated API files are hand-edited.

## CI Status

Required checks must pass on the final PR head before merge.

## Scans

- Secrets, fabricated data, private personal data, destructive data changes: no new blocking finding. Test fixtures stay under tests. Raw model replies go to the existing ignored local cache.
- The existing non-meeting exclusion now requires an explicit structured verdict for an entire recording. No caption changes were applied in review.

## Findings

- Fixed a cache lookup that could match a different recording with the same date and title. Recovery requires the requested video ID and skips any caption recovered after the scan.
- Fixed the loss of provider output on an output-token cap and the replay of successful chunks when a later chunk was rejected.
- Fixed malformed chunk results being silently merged and a fragment's non-meeting verdict being applied to the whole recording.
- Existing full-file Ruff debt remains in the older pipeline modules. New helpers and focused tests passed targeted Ruff checks.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first and branch convention | Yes | Closes #1574. |
| Data and privacy | Yes | No new served person fields. Restamp only restores a matching caption onto a row that is still excluded. |
| Package and docs placement | Yes | Python code lives in the LLM package. The development guide records the operator behavior. |
| Tests | Yes | 537 focused package and API tests passed locally before syncing with main. |

## Verdict

Approve with nits after required checks pass.
