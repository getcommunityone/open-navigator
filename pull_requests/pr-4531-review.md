---
pr: 4531
branch: docs/4463-tuscaloosa-catalog-loss-cause
title: "docs(youtube): name what removed Tuscaloosa's Jul-Oct videos the second time (#4463)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: d3cef26ce63c2304b8386ebd071c73952a23d240
verdict: approve
---

# PR Review: Tuscaloosa catalog loss cause (#4463)

## Summary

Docs only. The cause section moves from hypothesis to fact. The evidence is a warehouse comparison anyone can repeat:
the month-by-month refill on 2026-12-01 equals the channel's transcripts in `gold.event_documents`, and no bronze row
predates the refill. The cause is the documented 2026-11-30 bronze schema drop (#1607).

## Checks

- The counts were re-run read-only against the local warehouse on 2026-12-18.
- The relative links resolve to existing pages (`../development/bronze-drop-incident-2026-11-30.md`,
  `../development/bronze-rebuild-plan-2026-11-30.md`).

## Rules

No data, code or agent-rule change. No personal data: channel and table names only.
