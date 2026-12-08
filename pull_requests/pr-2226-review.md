---
pr: 2226
branch: feat/2205-curated-str-sources
reviewer: claude (coordinator review); supersedes the automated #648 pass
reviewed_at: 2026-12-07
verdict: approve-with-nits
---

# PR Review #2226

## Summary
A seed of 11 owner-requested, coordinator-verified sources (4 news, 7 official) with `stg_curated_topic_source` and `gold.topic_source`. All 11 match a jurisdiction, and titles are verbatim. Mis-attributed and unverifiable items from the pasted list were left out and recorded on #2205. Spot-checked in the warehouse. The mart is named `topic_source` because a seed and a model can't share a name. 29 tests pass. Gold only; not unioned into the news marts.

## Scans
Secrets: clean. Fabricated data: none; every row traces to IRS org data or a verified URL. Personal data: none;
these are organizations and public pages only. Destructive changes: none; new models, seeds and an opt-in flag.

## Findings
No blocking findings. Nits are tracked in follow-ups (#2228), or are noted in the PR body.

## Verdict
**approve-with-nits.**
