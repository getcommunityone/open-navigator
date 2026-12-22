---
pr: 4860
branch: docs/4298-one-minute-demo
title: "docs(launch): add verified one-minute demo script"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: reviewer
verdict: approve-with-nits
---

# PR Review: docs(launch): add verified one-minute demo script

## Summary

Adds `web_docs/docs/development/one-minute-demo-script.md`: a 60-second, silent-readable
(captioned) demo script built from live read-only `dev` Postgres (`2026-12-19`, Phenix City
Council LED street light decision `bcc5edc494230a3a7c520e5d5561d494`, `event_meeting_id = 4231`,
`video_id = ouXn_O5-GS8`, `Approved` `5 yes, 0 no`). Keeps `#4298` open (`Refs #4298`) for
audio/date verification, recording, owner approval, and publisher follow-up.

## Scope of Change

- `web_docs/docs/development/one-minute-demo-script.md`

## CI Status

Pending on `db3113d85` (`CI - Build & Test`, `PR conventions`, `Trusted author`, `CodeQL`
queued/in progress at review time). Author reported: `83 passed` (`test_brand_name.py`,
`test_seo.py`) and read-only `dev` Postgres verification of every ID, tally, quote, timestamp,
and URL.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- Line 46 caption (`"every answer links to the public record"`): optionally soften to
  `"answers link straight to the public record"` to avoid overclaiming on sparse/untagged rows.

## Verdict

**approve-with-nits**
