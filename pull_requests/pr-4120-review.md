---
pr: 4120
branch: fix/4119-ga-sync-timeout
title: "fix(hosting): skip gcloud's server check in the Analytics sync and correct its docs"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: the authoring session (no independent reviewer)
verdict: approve
---

# PR Review: skip gcloud's server check and correct the docs

## Summary
One environment setting on the `gcloud` call, a stricter limit test, and corrected docs.

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The docs name a service account by its short name only.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix
None.

## Checked on real data (2026-12-16)
The sync ran against the live property with this setting: 29 key events and 5 custom dimensions added, none missing on a fresh read.

## Verdict
Approve.
