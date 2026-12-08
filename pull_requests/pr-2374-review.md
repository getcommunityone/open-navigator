---
pr: 2374
branch: feat/2294-local-issue
title: "feat(mcp): local_issue: what a local government said, decided and scheduled on a topic"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: feat(mcp): local_issue: what a local government said, decided and scheduled on a topic

## Summary
Adds step 2 of the owner-approved help agent design (#2294): an MCP tool `local_issue(place, topic, limit)`. For one
place and one of the seven active curated topics, it returns five sections from existing API routes, each with
links and dates:
- what was said in meetings
- what was decided (on-topic decisions only)
- what's coming up
- local groups
- officials at their official contact

Speakers' names are dropped. A failing section returns `available: false` without sinking the rest. 8 known-answer
tests, including one that keeps `ACTIVE_TOPICS` in step with the activation seed. Approve.

## Scope of Change
- Files changed: 5 (+~330 / -1)
- Areas touched: packages (mcp-server), web_docs
- Commits: d6f469b6 feat(mcp): local_issue: what a local government said, decided and scheduled on a topic (#2294)
- Range reviewed: `origin/main..feat/2294-local-issue`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. Every item comes from an API response; empty sections are empty, with a note.
- Personal data: clean. Meeting speakers and decision speakers aren't passed on (tested). Officials are public
  officials at the official phone, email or site that `/api/officials/contacts` already serves.
- Destructive data changes: none.

## Strengths
- Each section is independent, so one slow or missing route doesn't hide the others.
- The topic list is guarded against drift from `topic_activation.csv` by a test.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None in this PR. Against the public site, the place lookup (`/api/jurisdictions/{id}/bodies`) returns 500, which
breaks every MCP tool there, not just this one: #2377.
### 🔵 Nits / suggestions (Minor)
- "How to comment" is a pointer to the agenda until comment instructions are extracted (noted in the design page).
