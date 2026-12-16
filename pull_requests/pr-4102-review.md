---
pr: 4102
branch: feat/4101-ga-key-events-sync
title: "feat(hosting): add the site's key events to Google Analytics automatically"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: the authoring session (no independent reviewer)
verdict: approve-with-nits
---

# PR Review: add the site's key events to Google Analytics automatically

## Summary
A command that compares the site's `ConversionEvent` list with Google Analytics and creates what is missing. The deploy
script runs it after a push, once it is set up.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No key file; the token is short-lived, comes from `gcloud`, and is never logged.
- **Fabricated data / personal data:** none.
- **Destructive changes:** none. The code only reads and creates; it has no delete or update call.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix
None open.

### 🔵 Nits (left)
- Not yet run against Google Analytics, because the service account doesn't exist. The first run should be the compare-only
  one.
- If a create call fails partway, the ones already made stay. The next run adds the rest.

## Verdict
Approve with nits.
