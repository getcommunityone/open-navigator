---
pr: 4560
branch: fix/4448-survey-keeps-sweeps
title: "fix(scrapers): a re-survey keeps every vendor sweep's portals, not only Municode's (#4448)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 49b0c880af6173c788a655176acd546d45b87e92
verdict: approve
---

# PR Review: the survey keeps every sweep's portals (#4448)

## Summary

The survey's replace step now spares every row whose `found_on` ends in `_sweep`, so portals the CivicClerk and eScribe
sweeps find survive a re-survey, as Municode's already did.

## Checks

- New test pins the rule; 204 related tests pass; no new lint findings.
- Read-only check on the local warehouse: the same 31 `municode_sweep` rows are kept and nothing else changes.

## Rules

- The change narrows what a re-survey replaces; it removes nothing new. Bronze only, no served data.
- Docs updated in the same PR.

## Nits

- None.
