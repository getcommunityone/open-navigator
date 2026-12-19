---
pr: 4682
branch: docs/4681-school-board-platforms
title: "docs(agents): record the owner's yes for BoardBook, eBoard and ParentSquare board files"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator (rules-text change, read in full)
verdict: approve
---

# PR Review: docs(agents): record the owner's yes for BoardBook, eBoard and ParentSquare board files

## Summary
Records two decisions the owner gave in this session on 2026-12-18: BoardBook and eBoard join the AGENTS.md public
meeting platforms (needed before #4575's readers), and ParentSquare gets a narrow exception for public, no-sign-in
school board agenda and minutes files on `files.smartsites.parentsquare.com`, replacing #4656's link-only
recommendation. The privacy page and meeting-platform-readers page say the same. Approve.

## Scope of Change
- Files changed: 3 (+34 / -4)
- Areas touched: AGENTS.md, web_docs
- Commits: a05c7e781 docs(agents): record the owner's yes for BoardBook, eBoard and ParentSquare board files (#4681)

## Scans
- Secrets: none. Fabricated data in a served path: none (docs only; 2,346 files and 274 places counted from
  `bronze.bronze_jurisdiction_page_link` on 2026-12-18). Personal data: none. Destructive data changes: none.

## Checks against the rules
- Agent-rule change: the owner asked for it in their own words, which the standing merge rule covers (#758).
- The ParentSquare exception stays inside the Minors and students rule: students are never named, quoted or tagged in
  served data, and messages, posts, feeds, groups and directories stay unfetched.
- It mirrors the PowerDMS precedent: limited to agendas and minutes, no sign-in, a no from the government or the
  vendor stops the read, and the terms tension is stated plainly rather than hidden.
- The earlier link-only record in `meeting-platform-readers.md` is kept and dated, not rewritten.

## Findings
None blocking.

## Nits
- The privacy page's vendor list was missing PowerDMS; this PR adds it alongside BoardBook and eBoard.

## CI
Documentation Build, Frontend Build, API Types, PR conventions, Trusted author and CodeQL pass on a05c7e781; Backend
Tests was still running when this was written.
