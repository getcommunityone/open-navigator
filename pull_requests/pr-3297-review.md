---
pr: 3297
branch: fix/3283-docs-relative-links
title: "fix(docs): repair links to the file limits and architecture guides"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: Cursor coordinator and github-actions
head_sha: b4c4a1a5f159f65329ec441d3d5cb633c91b10e2
verdict: approve
---

# PR Review: fix(docs): repair links to the file limits and architecture guides

## Summary

Two links pointed to filenames that do not exist in the source directories.
The replacements lead to the existing file limits guide and the three-service overview.
Both generated articles link to the intended pages, so I approve this change.

## Scope of Change

- Files changed: 2 (+2 / -2), both under `web_docs/docs`
- Commit: b4c4a1a5f fix(docs): repair links to the file limits and architecture guides
- Range reviewed: `b618028ea..b4c4a1a5f`; 278d4676e adds the automated review only.

## CI Status

| Check | Status on 278d4676e at review |
|---|---|
| Frontend Build | Queued |
| Documentation Build | Queued; passed locally |
| Backend Tests | Queued |
| API Types | Queued |
| PR conventions | No result yet |

## Scans (secrets, fabricated data, personal data, destructive data changes)

Secrets: clean. Fabricated data: clean. Personal data: clean. Destructive data changes: clean.

## Strengths

- The labels describe the destinations. Relative Markdown links let Docusaurus resolve the base path.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. Existing setup, storage and other build warnings are tracked in #3289, #3290 and #3296.

### 🔵 Nit (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue and branch | Yes | Closes #3283; four required sections and matching branch. |
| Commit | Yes | Conventional, with attribution on the fix. |
| Docs and tests | Yes | Two existing pages under web_docs/docs; routes unchanged. |
| Privacy, data integrity | Yes | Only link labels and destinations changed. |
| Python, warehouse, API, UI and telemetry | N/A | No executable changes. |

## Test Coverage

Both targets failed the relative file check before the patch and passed afterward.
`cd web_docs && npm run build` succeeded without warnings from either source.
JSDOM found the article anchors pointing to `/docs/guides/huggingface-limits` and
`/docs/architecture`, and both destination HTML files exist. Editor diagnostics and
`git diff --check` were clean.

## Verdict

**approve**
