---
pr: 3852
branch: docs/2754-hosted-community-sites
title: "docs(web_docs): design for free hosted websites for places with none"
author: claude (cloud worker 5)
reviewed_at: 2026-12-15
reviewer: cloud worker 5
verdict: approve
---

# PR Review: docs(web_docs): design for free hosted websites for places with none

## Summary
Docs only (Refs #2754). Adds `web_docs/docs/development/hosted-community-websites-design.md`, the design for the owner's go / no-go. It covers each Done-when point:
- who it serves, and what the page shows (real records only, each with an empty state);
- how it differs from the existing place pages;
- the not-official banner linking the governing body;
- the `.gov` steps (only a government can request one);
- owner-only outreach at official addresses;
- claiming and editing, the optional donation (free without it, changes nothing shown), privacy limits and risks.

Verdict: approve.

## Scope of Change
- Files: 1 new doc page (plus the bot's placeholder review, replaced by this file)
- Range reviewed: `origin/main...docs/2754-hosted-community-sites`

## CI Status
| Check | Status |
|---|---|
| Documentation Build | see PR checks |
| Frontend Build / Backend Tests / API Types | see PR checks (no code change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: the page states no candidate counts. It defers them until town websites are matched (#2577), because the 2026-12-09 count overstates towns.
- Personal data: none. The design keeps residents as "First L." and allows no contact unasked.
- Destructive data changes: none.

## Rules checked
- AGENTS.md Contact: only the owner contacts a government, at its official address. No automation.
- AGENTS.md "Admin pages live in agile-navigator": donation records stay out of this repo.
- Frontmatter present, kebab-case filename, under `web_docs/docs/development/`. Relative links resolve to existing pages.

## Findings
### 🔴 Blocking
None.
### 🟡 Should fix
None.
### Nits
- The page's address (a path or a subdomain) is left to the owner at go. That is intended, and noted here so it isn't missed.
