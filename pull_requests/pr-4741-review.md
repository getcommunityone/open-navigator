---
pr: 4741
branch: docs/4739-cite-internet-archive
title: "docs(citations): credit the Internet Archive and Open Publica's archive.org collection"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: coordinator (same session that wrote the change; docs only)
verdict: approve
---

# PR Review: credit the Internet Archive and Open Publica's archive.org collection

## Summary

Adds an Internet Archive entry to `CITATIONS.md`, crediting archive.org and Open Publica's collection there, which we
already read for meeting audio, speaker stills and playback. It names the Community Media collection that #4740 will
catalog. Every link was checked live. Docs only. Verdict: approve.

## Scope of Change

- Files changed: 1 (+40 / -0, not counting this review file)
- Areas touched: root docs (`CITATIONS.md`)
- Commits:
  - `fbbaab63e` docs(citations): credit the Internet Archive and Open Publica's archive.org collection
  - `24997c3a2` docs(pr-4741): auto-write rubric review [skip review]
- Range reviewed: `a0b0e02a3..24997c3a2`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending on the review commit |
| Documentation Build | pending on the review commit |
| Backend Tests | pending on the review commit |
| API Types | pending on the review commit |
| PR conventions | pending on the review commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean.
- **Fabricated data in a served path:** clean. No served path changed.
- **Personal data and privacy:** clean. No individual uploader is named.
- **Nonprofit and neutral:** clean. The entry describes the source in neutral words and says "for information and
  research only".
- **Destructive or bulky data changes:** none.

## Strengths

- It credits a source we already depend on, and Open Publica with it.
- It states how we read the source (identity, pace, stop on 403 or 429), consistent with AGENTS.md "Scraping".

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The BibTeX title is archive.org's own page title; a shorter `Internet Archive` would also do.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #4739 has the four parts and the Attributes table (SRC / SRC-13.1), filed in Jira as SCRUM-2813. |
| Conventional Commits | ✅ | `docs(citations): …` with the co-author trailer. |
| Docs | ✅ | `CITATIONS.md` is one of the agreed root files. |
| Other rules | n/a | No code, data or UI. |

## Test Coverage

No code. The six links in the entry returned HTTP 200 on 2026-12-19.

## Verdict

**approve.** Merge once the required checks are green on the head commit.
