---
pr: 3339
branch: docs/3290-storage-guide
title: "docs(deployment): the storage guide describes where data lives today (#3290)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 077caacef4608bab2f6ebbc5c89a0da028b15382
verdict: approve
---

# PR Review: docs(deployment): the storage guide describes where data lives today (#3290)

## Summary

Automated review (#648) for PR #3339 on `docs/3290-storage-guide`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_docs/docs/deployment/storage.md`

## CI Status

See the PR checks on `077caacef460`.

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

## Coordinator review

Checked by the overnight coordinator (2026-12-12).

- Every rule the page states comes from a governed source: `data/cache/` is never deleted (`CLAUDE.md`, Database
  Access); production on Lakebase and Neon for development (`deployment/lakebase-production.md`); publishing waits for
  the owner and bronze keeps sources whole (`AGENTS.md`); GPU only on the owner's Colab with a yes per run
  (`development/gpu-compute-decisions.md`). The page quotes no storage figures; it links Hugging Face's own limits page.
- The removed advice is exactly what the issue named: delete raw files after upload, "free and unlimited" storage,
  Kaggle GPUs, stale scripts. Route and `sidebar_position` unchanged.
- Local docs build succeeds with 0 broken-link entries. No data, secrets or personal data involved.

Verdict: **approve**.
