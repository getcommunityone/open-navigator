---
pr: 3734
branch: docs/2297-meeting-actions-design
title: "docs(conversion): design write, call or attend for every meeting and its conversion events"
author: claude (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: coordinator
head_sha: 843e304
verdict: approve-with-nits
---

# PR Review: docs(conversion): design write, call or attend for every meeting and its conversion events

## Summary

Refs #2297. A design page only (`web_docs/docs/development/meeting-actions-and-conversions.md`), the first Done-when
item. Facts checked against the code: `topic_upcoming` columns (`location` nullable, no comment-rule column),
`contact_official` (`is_current`, `email_source_url`, `phone` only for current officials), `instrumentation.ts`
(no exporter without an endpoint), `core_lib.http.ratelimit` (#2280), and `/analytics` being a public route.

**Hold for the owner:** the page asks two owner decisions (the event sink and where the admin chart lives) and says
merging confirms the MCP tool names, so this PR is left for the owner to merge rather than self-merged.

## Scans

- Secrets, fabricated data, personal data, destructive changes: none. The page requires empty states and a closed,
  identity-free event attribute list.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

## Nits
- The two-hour default `DTEND` is a design choice; the page labels it as an estimate, which the owner may prefer to drop.

## Update (2026-12-15)
The owner answered both open questions in the coordinator session: the event sink is the recommended endpoint, and the funnel chart is a mirror in agile-navigator. Both choices are now written on the page as dated decision lines. No other change, and the verdict stands.
