---
pr: 4001
branch: feat/626-drip-warehouse-transcript
title: "feat(llm): browser Gemini drip sends the warehouse transcript"
author: claude (cloud worker 6, round 5)
reviewed_at: 2026-12-16
reviewer: claude (self-review against the rubric, findings verified with tests)
verdict: approve-with-nits
---

# PR Review: feat(llm): browser Gemini drip sends the warehouse transcript

## Summary
Refs #626. The browser drip now puts the meeting's warehouse captions in Part 1's `<transcript>` slot, tells Gemini
the YouTube URL is metadata, skips videos with no transcript, and adds `--newest` (with the transcript filter) and
`--only-has-transcript`. The change is local to `browser_policy_analysis.py`; the API path keeps its own builder and
the new `build_user_message` flag defaults off. Nothing runs a model in CI. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: packages/llm (one module, one new test file), web_docs (new page)
- Range reviewed: `origin/main...feat/626-drip-warehouse-transcript`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see PR checks |
| Documentation Build | see PR checks |
| Backend Tests | see PR checks |
| API Types | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: none.
- Fabricated data: none. The prompt carries only warehouse text; a video without it is skipped.
- Personal data: none added. Captions are public meeting records already in bronze; no speaker is named by this code.
- Destructive data changes: none (read-only `SELECT`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- A skipped video still waits for nothing, but the tab reset and delay for the next video happen as before; a long run of skipped videos costs no Gemini sends, only log lines.
- The MEDIA CONTEXT task line still mentions "If you cannot access the video directly" in transcript mode; harmless, as the line before tells the model not to watch it.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New code in `packages/`, no `scripts/` | ✅ |
| Paid/GPU runs | ✅ none started; the browser drip uses the owner's subscription and only the owner runs it |
| Docs with the change | ✅ new page under `web_docs/docs/development/` |
| Conventional Commit, `Refs #626` | ✅ |

## Test Coverage
`packages/llm/tests/test_browser_drip_warehouse_transcript_626.py`: 10 passed. All tests touching the module: 164 passed.

## Verdict
approve-with-nits
