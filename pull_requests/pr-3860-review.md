---
pr: 3860
branch: feat/2970-meeting-audio-all-scope
title: "feat(audio): add an all-meetings scope to the meeting audio downloader at 24 kbps mono Opus"
author: jcbowyer (cloud worker 7)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(audio): add an all-meetings scope to the meeting audio downloader at 24 kbps mono Opus

## Summary
This is the first slice of #2970. It adds `--scope all-meetings` to the existing YouTube meeting-audio downloader, with
a 24 kbps default and mono re-encoding, and records the owner's 2026-12-09 widening on the decision page. Nothing is
downloaded or written. The new scope reuses the existing inventory, backoff and Azure storage. The diff is small and
tested. Approve with one nit.

## Scope of Change
- Files changed: 3 (+~110 / -~15)
- Areas touched: packages (scrapers), web_docs
- Commits: 6d9ddbd feat(audio): add an all-meetings scope to the meeting audio downloader at 24 kbps mono Opus
- Range reviewed: `origin/main...6d9ddbd`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; must be green before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No cookies or keys. The cookies path handling is unchanged.
- Fabricated data: clean. Nothing served. The doc's 300,000 hours and 3.3 TB are the issue's warehouse counts.
- Personal data: clean. Audio of public government meetings only, as the owner's decision says.
- Destructive data changes: none. Nothing under `data/cache` is deleted.

## Strengths
- One query tail shared by both scopes, and a test checks that they stay equal.
- The scraping limits are unchanged and stated again in the doc: one at a time, back off and then stop, no proxies.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `packages/scrapers/src/scrapers/youtube/README_AUDIO_DOWNLOAD.md` still describes the Google Drive flow and the
  data-center scope only. Fold it into the decision page or refresh it when the multi-source slice lands.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2970-…`; `Refs #2970` (slice); the issue has all four parts |
| Conventional Commits | ✅ | |
| New Python in `packages/` | ✅ | Changes stay in `packages/scrapers` |
| Scraping and privacy (AGENTS.md) | ✅ | The owner's exception is recorded in the owner's own words; every limit is kept |
| Docs | ✅ | Decision page updated in the same PR |
| Tests | ✅ | 4 new tests; 26 passed locally |

## Test Coverage
Tested: the scope SQL shape, the flag and its defaults, and the mono ffmpeg argv. Not tested: running the SQL against
a real warehouse, because no database is reachable from the cloud session.

## Verdict
**approve-with-nits.** Merge once the required checks are green.
