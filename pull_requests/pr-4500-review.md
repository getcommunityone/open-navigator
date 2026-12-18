---
pr: 4500
branch: docs/4499-municode-citation
title: "docs(citations): credit Municode (Meetings and Library) (#4499)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: 50db7b1a15dfaba90b9656bae9471cc6562b5309
verdict: approve
---

# PR Review: credit Municode (Meetings and Library) (#4499)

## Summary

Adds a **Municode (CivicPlus)** entry to the Data and Citations page under Meeting agenda and video platforms, with
the section list and Quick Navigation card updated. It covers Municode Meetings (portals we read, #4433/#4438) and
Municode Library (linked to, not read while it shows a bot check), with a BibTeX entry.

## Checks

- Documentation Build passed in CI. The new links point at existing pages and the `#municode-meetings-4433` heading.

## Rules

- Matches AGENTS.md: public meeting platforms are read as public record; public laws are law text only, a bot check
  stops the read, and the text is never used for training. No privacy, neutrality or data impact.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### Nits

None.
