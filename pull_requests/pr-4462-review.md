---
pr: 4462
branch: cursor/fix-3443-pass2-over-tier-chunks-c8ad
title: "fix(llm): read Pass 2 over-tier meetings in turn windows (#3443)"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cloud agent (same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: Pass 2 over-tier chunking

## Summary

When Pass 2's full prompt is over the 100k-token price tier, the transcript is read in consecutive turn windows
under the tier and the answers are merged into one report. Meetings that still cannot be chunked stay
`analyze_over_tier` so the batch continues. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 3 (+522 / -9) plus the cherry-picked conventions commit
- Areas touched: packages (llm)
- Commits:
  - `2bbf65713` chore(ci): accept Cursor cloud agent branch names in PR conventions
  - `470d83a95` fix(llm): read Pass 2 over-tier meetings in turn windows (#3443)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| (pending at review write) | not yet reported on this head |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean (no api/web_app served numbers).
- Personal data: clean (Pass 2 privacy rules unchanged; residents stay First L. in prompts).
- Destructive / bulky data changes: clean.

## Strengths

- Reuses the sides-pass turn-boundary splitter; turn ids stay global for quote checks after merge.
- Batch set-aside path remains when chunking is impossible.
- Unit tests cover windowing, merge renumbering, and the analyze entry path without paid calls.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None verified.

### 🔵 Nits / suggestions (Minor)

- Chunk path does not escalate a failed window to Sonnet; a merge that fails checks returns `failed_checks` only.
  Acceptable for the first slice; a follow-up can escalate weak windows.
- Pre-transcription “certain over tier” skip (#3409) is unchanged; ~280+ minute meetings still never get a transcript
  to chunk. Out of scope here; note on #3443 if those should be transcribed next.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Refs #3443 (Huntsville run still open) |
| Conventional Commits | yes | |
| New Python in packages/ | yes | |
| Tests | yes | |
| Shared libraries | yes | llm tests run |

## Test Coverage

- Ran: `test_pass2_chunking_3443.py` (6 passed); existing over-tier batch tests (3 passed); ruff clean.
- Not ran: paid Claude analyze of Huntsville 2026-04-23.

## Verdict

**approve-with-nits.** Safe code path for the remaining #3443 Done-when item; merge when CI is green. Keep #3443
open until an approved run reads Huntsville with this code.
