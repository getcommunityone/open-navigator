---
pr: 5730
issue: 5717
branch: feat/5717-archive-org-agendas
title: "feat(ingestion): find agendas and minutes through archive.org (#5717)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: 98425fc83e79aff5aa16d23752617fcd2bf08fbf
verdict: approve
---

# PR Review: find agendas and minutes through archive.org (#5717)

## Summary

Stores the description of each archive.org item, picks out the links that open one meeting's agenda, minutes or packet, and
asks the Wayback Machine which agendas it kept from a town's own website. Nothing is loaded and no page changes.

## Scope of Change

`ingestion.internet_archive.catalog` (one column, one fill mode), `meeting_links` and `government_documents` (new), one GitHub
Actions workflow, a 40-row fixture of places and websites, the source's yml and the docs page.

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None open. An independent review found these, all fixed with tests before the pull request:

- A CivicPlus path on any host was trusted. It now needs a government, platform or own host.
- A folder name typed every file under it. It now types a file only when the file is named by its date or number.
- "Next", "previous" and "last ... meeting" links of several words were kept. They are left out.
- A label written after an address was given to the next address. It stays with its own; an unclear one types neither.
- Files called latest, a form, or a whole year's were kept. They are left out.
- A website that is a folder on a shared domain was asked about the whole domain. It is asked about that folder only.
- Pull request runs could cancel a waiting nightly run. They have their own group.
- Two places in the sample had another government's website. They were replaced, and #5729 tracks the wrong websites.

### ⚪ Nits

None.

## Data and privacy

- Descriptions are kept whole in bronze and served nowhere (AGENTS.md, #2313).
- The Wayback reader names `open-navigator`, makes one request at a time at least 2.5 seconds apart, and stops on a 403, a second
  429 or three refused connections. No login, no bot check, no database and no secrets in the workflow.

## Tests

335 passed (`packages/ingestion/tests/test_internet_archive_*.py`), ruff clean, 250 contracts valid.
