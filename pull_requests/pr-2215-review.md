---
pr: 2215
branch: feat/2204-str-alliances
reviewer: claude (coordinator review); supersedes the automated #648 pass
reviewed_at: 2026-12-07
verdict: approve-with-nits
---

# PR Review #2215

## Summary
Adds `gold.str_alliance` (42 STR host and owner alliances from `gold.mdm_organization`, by scope) and an exclusion seed of 50 hand-reviewed false matches. It links 34 alliances to jurisdictions and counts STR-topic meetings there. Coordinator fix: consolidated city-counties now match on their leading city, so Nashville links with 164 STR meetings. Low meeting counts elsewhere come from topic-link coverage (Dallas has 130 meetings and 0 STR links, #2228), not from this model. 18 tests pass. Gold only.

## Scans
Secrets: clean. Fabricated data: none; every row traces to IRS org data or a verified URL. Personal data: none;
these are organizations and public pages only. Destructive changes: none; new models, seeds and an opt-in flag.

## Findings
No blocking findings. Nits are tracked in follow-ups (#2228), or are noted in the PR body.

## Verdict
**approve-with-nits.**
