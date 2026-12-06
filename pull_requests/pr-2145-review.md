---
pr: 2145
branch: fix/2144-codeql-ssrf-argv
title: "fix(api): close CodeQL SSRF and command-line alerts"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: github-actions
head_sha: d5dc534da92ff7e2e058033e9c48b8fdc3073446
verdict: approve
---

# PR Review: fix(api): close CodeQL SSRF and command-line alerts

## Summary

Automated review (#648) for PR #2145 on `fix/2144-codeql-ssrf-argv`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/routes/batch_job_sources.py`
- `api/routes/deployments.py`
- `api/routes/documents.py`
- `api/routes/meeting_comparison.py`
- `tests/test_document_proxy.py`

## CI Status

See the PR checks on `d5dc534da92f`.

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

## Agent review (Claude, 2026-12-06)
- Verified: the gap fetch now goes through `fetch_public_document`, which checks every redirect hop against `_validate_public_url`; tests cover inward (127.0.0.1, 169.254.169.254) and public redirects.
- Both fetch paths use the URL stored in `event_meeting_document`, not request input.
- Argv in `deployments.py` and `batch_job_sources.py` now comes from module constants or registry keys only.
- Scans: no secrets, no fabricated data, no personal data, no destructive data changes.
- Verdict stays **approve**.
