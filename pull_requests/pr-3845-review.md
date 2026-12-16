---
pr: 3845
branch: feat/3119-archive-item-flag
title: "feat(llm): read an archive.org item by identifier and label each Pass 1 read's route"
author: cloud worker 1 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): read an archive.org item by identifier and label each Pass 1 read's route

## Summary
Adds `transcribe --archive-item <identifier>` (validated, mutually exclusive with `--media-url`) on top of the
existing archive.org path, and records `diarization_route` on every Pass 1 result. A small, code-only slice of #3119:
no paid call, no download. Tests use fakes. Approve with nits.

## Scope of Change
- Files changed: 5 (+~120 / -1)
- Areas touched: packages (llm), web_docs
- Commits: ff3b1d5 feat(llm): read an archive.org item by identifier and label each Pass 1 read's route (#3119)
- Range reviewed: `origin/main..ff3b1d5`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean on all four. No keys, no served data, no personal data; nothing deleted. The download path is unchanged and still
identifies as `open-navigator` and stops on 403/429 (AGENTS.md scraping rules).

## Strengths
- Reuses the tested download path instead of a second archive.org client.
- Rejects URLs and paths in `--archive-item` before any request.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `audio_extract.py`: `diarization_route` is imported inside `_transcribe` (as `MeetingAudio` already is) to keep the
  module's import cost unchanged; verified no local name clashes with it.
- The route lands in the result JSON only; carrying it into bronze is listed as remaining on #3119.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `feat/3119-...`, `Refs #3119` (one part) |
| Conventional Commits | Pass | |
| New Python in `packages/` | Pass | |
| Telemetry and logging | Pass | loguru unchanged |
| Tests | Pass | 4 new + 2 assertions on existing end-to-end fakes |
| Shared libraries | Pass | ran the llm audio tests touching these modules |
| GPU and paid compute | Pass | no run; the first paid run waits for the owner |

## Test Coverage
115 passed locally across the five audio test files; 2 failures need `anthropic` (absent from the isolated venv) and
fail identically on `main`. `ruff check` clean.

## Verdict
approve-with-nits: merge once required checks are green.
