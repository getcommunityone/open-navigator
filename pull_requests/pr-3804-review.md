---
pr: 3804
branch: docs/3790-volunteer-guide
title: "docs(volunteers): guide volunteers through a first task"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Codex Cloud independent coordinator and documentation agent
head_sha: 6eeebe9314e0f374a0a1846f0c7898bdf3c75b25
verdict: approve
---

# PR Review: docs(volunteers): guide volunteers through a first task

## Summary
The README leads to four starter tasks with a weekly commitment and a place to record results. Readers can check a meeting without a development environment. The issue stays open to track volunteer participation.

## Scope of Change
- Files changed: 2 (+68 / -0)
- Areas touched: web_docs and README
- Commits: b684836 docs(volunteers): guide volunteers through a first task
- 6eeebe9 docs(readme): link the volunteer guide
- Range reviewed: `bea129f..6eeebe9`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | queued |
| Documentation Build | queued |
| Backend Tests | queued |
| API Types | queued |
| PR conventions | not listed at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Automated review also approved. Secrets clean. Fabricated data clean. Personal data clean. Destructive changes clean. Volunteer targets and the public maintainer handle come from #3790.

## Strengths
Each role leads to a concrete record of the work. Public comments exclude contact details. Crawl guidance sets clear limits.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Four sections, matching branch, Refs #3790 for partial completion |
| Conventional Commits | Yes | docs scopes and co-author trailers |
| No fabricated data | Yes | Issue supplies the commitment and volunteer count |
| Docs | Yes | Requested path, YAML frontmatter and README link |
| Python, dbt, naming, keys, calendar years, filters, evidence, telemetry, libraries | N/A | Documentation only |
| Tests | Yes | Link checks and build |

## Test Coverage
Independent review confirmed the four role instructions, time commitment, privacy safeguards and README entry. Relative links and `git diff --cached --check` passed. `cd web_docs && npm run build` passed. Verified the guide title in `build/docs/volunteers/index.html`.

## Verdict
Approve. Wait for green required checks on the latest head. #3790 remains open.
