---
pr: 5414
branch: fix/5413-xml-and-download-hardening
title: "fix(ingestion,accessibility): guard XML parsing, bound S3 paging, and clean up .part files"
author: BlueHopper6
reviewed_at: 2026-12-29
reviewer: github-actions
head_sha: ad3d2870c15b733ec5d52777e465ef30a88f39ac
verdict: approve
---

# PR Review: fix(ingestion,accessibility): guard XML parsing, bound S3 paging, and clean up .part files

## Summary

Automated review (#648) for PR #5414 on `fix/5413-xml-and-download-hardening`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/accessibility/src/accessibility/verapdf_cli.py`
- `packages/ingestion/src/ingestion/givingtuesday/download.py`
- `pull_requests/pr-5414-review.md`
- `tests/test_xml_and_download_hardening.py`

## CI Status

See the PR checks on `ad3d2870c15b`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**
