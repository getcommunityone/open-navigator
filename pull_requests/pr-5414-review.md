---
pr: 5414
branch: fix/5413-xml-and-download-hardening
title: "fix(ingestion,accessibility): guard XML parsing, bound S3 paging, and clean up .part files"
author: BlueHopper6
reviewed_at: 2026-12-26
reviewer: github-actions
head_sha: 6b4a4caa8659fb43f8238ea2120cc5c71cab1a10
verdict: approve
---

# PR Review: fix(ingestion,accessibility): guard XML parsing, bound S3 paging, and clean up .part files

## Summary

Automated review (#648) for PR #5414 on `fix/5413-xml-and-download-hardening`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/accessibility/src/accessibility/verapdf_cli.py`
- `packages/ingestion/src/ingestion/givingtuesday/download.py`
- `tests/test_xml_and_download_hardening.py`

## CI Status

See the PR checks on `6b4a4caa8659`.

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
