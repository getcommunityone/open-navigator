---
pr: 3234
branch: fix/3231-openpublica-download-resume
title: "fix(llm): resume dropped archive.org downloads and refuse a partial OpenPublica meeting (#3231)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (a focused follow-up to #3220, whose subagent review covered this module)
verdict: approve
---

# PR Review: fix(llm): resume dropped archive.org downloads and refuse a partial OpenPublica meeting (#3231)

## Summary
This fixes the two download failures from the paid #3206 run. A dropped MP3 download now resumes with an HTTP Range
request, and ffmpeg now reconnects. A download that still comes out short fails as `download incomplete` and is never
transcribed as the whole meeting. The 12-11 Huntsville stub would have been refused at 1,199 s of 22,260. The resume
stays polite: one request at a time, at most 3 resumes with growing waits, and a 403 or 429 still stops. Approve.

## Scope of Change
- Files changed: 4 (+320 / -16)
- Areas touched: packages (llm), web_docs
- Commits: 3fd784b5a fix(llm): resume dropped archive.org downloads and refuse a partial OpenPublica meeting (#3231)
- Range reviewed: `origin/main...3fd784b5a`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at writing; merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data:** clean.
- **Scraping:** the resume reads the same public file again from the byte reached. It waits 15, 30 and 45 s, keeps the
  same `open-navigator` UA, and the 403/429 rule still applies on every request. This is not retrying harder.
- **Destructive changes:** none. The only file rewritten is the run's own temporary download, when the host ignores
  the range.

## Strengths
- The guard checks against archive.org's own length for the file, which is more reliable than OpenPublica's listed
  minutes. It falls back to a looser 80% check against the listed minutes, so the government fallback path is covered too.
- `iter_bytes()` without a chunk size writes bytes as they arrive, so the resume offset is always the true size on disk.
  A test caught the 1 MB-buffer version losing that.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- An ffmpeg read that reconnects still depends on the server honouring ranges for an mp4. The length guard is the
  backstop when it doesn't. No change needed.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #3231, four parts; `Closes #3231` |
| Conventional Commits | yes | |
| New Python in `packages/` | yes | |
| Docs | yes | Pass 1 section updated |
| Tests | yes | 7 new tests, each failing before the change |
| Shared libraries | yes | `pytest packages/llm`: 1,238 passed |

## Test Coverage
Run locally: `pytest packages/llm`, 1,238 passed; ruff clean. No network and no paid call.

## Verdict
Approve. Merge when required CI is green.
