---
pr: 4122
branch: feat/4121-group-key-events
title: "feat(analytics): group the key events into 7, with the action as a parameter"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: the authoring session (no independent reviewer)
verdict: approve-with-nits
---

# PR Review: group the key events into 7

## Summary
`track()` sends an action as `take_action` or `share_action`, with the action's code in `content_type`. Follows, the town
newsletter and alerts get their own names. The sync unmarks the old names and adds the new ones.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets / fabricated data:** clean.
- **Personal data:** the parameters are unchanged and still pass `cleanParams`.
- **Destructive changes:** the sync can now delete a key event in GA. It deletes only names in `RETIRED_EVENTS`. That unmarks
  them and keeps their collected data.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix
None open.

### 🔵 Nits (left)
- Reports that span the change have to add the old event names to the new ones; the docs say how.
- The delete call has run only against a fake. The dry run against the live property listed the right names.
- After a deploy, a few hits under the old names aren't counted as key events while the Space builds.

## Verdict
Approve with nits.
