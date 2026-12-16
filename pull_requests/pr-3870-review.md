---
pr: 3870
branch: feat/2990-comment-stance-classifier
title: "feat(comments): Haiku comment stance classifier CLI with checks, resume and eval"
author: cloud worker 1 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(comments): Haiku comment stance classifier CLI with checks, resume and eval

## Summary
Adds `llm.claude.comment_stance`, a package CLI that classifies comment segments with one Haiku call each, checks every
answer in code, writes resumable JSON lines and scores saved answers against hand labels, plus the governed docs page.
No paid run; tests use a fake client. Approve with nits.

## Scope of Change
- Files changed: 3 (+~600)
- Areas touched: packages (llm), web_docs
- Commits: be99d80 feat(comments): Haiku comment stance classifier CLI with checks, resume and eval (#2990)
- Range reviewed: `origin/main..be99d80`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (the SDK finds its own credential).
- Fabricated data: clean; the pilot figures in the doc are the issue's measured numbers, and v1's eval row says "not run".
- Personal data / privacy: the prompt forbids sensitive traits and names; questions with redactions, emails or phones are
  dropped; output stays in `data/cache` (not committed); the doc says possible minors are never exported. No served path.
- Destructive: none.

## Strengths
- Evidence must be verbatim in the segment, so a quote can't be invented.
- Cap checked against each call's worst case before sending; dry run sends nothing.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `classify` doesn't itself know about `possible_minor`; exclusion is the (not yet written) exporter's job, as the doc
  says. Worth asserting in the exporter's tests.
- Token estimate for the cap is characters / 3.5 rather than `count_tokens`; the worst case uses the full output cap,
  so it stays conservative in practice.
- No usage-log row per call yet (side_reasons logs through `llm.usage`); tokens and cost are in each JSON line.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `Refs #2990` |
| Conventional Commits | Pass | |
| New Python in `packages/` | Pass | `python -m llm.claude.comment_stance` |
| Telemetry and logging | Pass | loguru |
| Docs | Pass | comment-stance-classifier.md |
| Tests | Pass | 13 |
| Paid compute | Pass | no run; doc says the eval and full run wait for the owner |
| Privacy | Pass | see scans |

## Test Coverage
13 passed locally (isolated venv); ruff clean.

## Verdict
approve-with-nits: merge once required checks are green.
