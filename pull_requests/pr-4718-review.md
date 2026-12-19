---
pr: 4718
branch: docs/2928-district-boundary-survey
title: "docs(special-districts): survey public boundary sources for top 8 states (#2928)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: docs(special-districts): survey public boundary sources for top 8 states (#2928)

## Summary
Docs-only addition of `web_docs/docs/development/special-district-boundaries-survey.md` (+49), surveying public GIS boundary sources across the top 8 tracked special-district states (`CA`, `IL`, `CO`, `FL`, `TX`, `WA`, `PA`, `NY`) and recommending **CO** (`DOLA`), **WA** (`DOR`), and **TX** (`TCEQ` / `TWDB` / `TxGIO`) for the first wave of `ingestion.special_districts.boundaries` (`Refs #2928`).

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Docs-only; marks unread licences as **verify before bulk load** rather than assuming terms.
- **Privacy and data ethics:** Clean. No private-person data; `REV.GIS.Tech@illinois.gov` is a published public-role agency contact.
- **Conventions & sync:** Clean. Branch `docs/2928-district-boundary-survey` (slug 24 chars), `Refs #2928`, Jira Attributes table (`CIV (#2870)` / `CIV-2.2 (SCRUM-1591)` / `SCRUM-1809`), `jcbowyer`, no overlap with open PRs #4716/#4717 or `origin/main`.

## Verification
- Full diff, issue #2928, open PR list, and `origin/main` duplicate check inspected directly.
- Docusaurus build and remaining CI checks should be confirmed green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `web_docs/docs/development/special-district-boundaries-survey.md`: **addressed in follow-up commit** — switched GitHub-style `> [!NOTE]` to Docusaurus `:::note ... :::`.
- `web_docs/docs/development/special-district-boundaries-survey.md`: **addressed in follow-up commit** — noted explicitly that `fgdl.org` (FL) and `pasda.psu.edu` (PA) are university-hosted clearinghouses (`.org`/`.edu`).
- Confirm exact licence/terms and machine-readable download URLs for **CO**, **WA**, and **TX** before coding the loader PR so #2928's Done-when bullet is fully satisfied.
