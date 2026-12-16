---
pr: 3882
branch: feat/3100-town-meeting-classifier
title: "feat(ingestion): tell town meeting recordings from their titles by rules"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only, ran about 30 titles) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(ingestion): tell town meeting recordings from their titles

## Summary
This PR adds the first slice of #3100 (Refs). `town_meeting_form(title)` returns `open`, `representative` or `None` by rules, and a read-only CLI lists the bronze videos it tags. The reviewer ran about 30 realistic titles and found real errors. The first version vetoed a title if certain words appeared anywhere in it, so "Annual Town Meeting at Town Hall" and "Special Town Meeting - Governor Healey remarks" were lost. `rep\.\b` never matched, and `representative\s+(?!town)\w+` dropped real representative town meetings. The fix commit rewrites the rules. Negatives now apply only to the words next to "town meeting" (room, TV, warrant hearing, a politician's name). A qualified title (annual, special, representative, RTM) wins. A bare "town meeting" still needs the rest of the title to name no other body. Every reviewed title is now a regression test. Verdict: approve-with-nits.

## Scope of Change
- Files: `packages/ingestion/src/ingestion/meetings/town_meeting.py` (new), its tests (new), `web_docs/docs/development/town-meeting-recordings.md` (new), plus this review.

## CI Status
| Check | Status |
|---|---|
| Backend Tests (runs packages/ingestion/tests) | see PR checks |
| Other required checks | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The doc's counts (0 bodies, 72 videos) are the issue's dated warehouse counts, and no seed of towns is invented.
- Personal data: clean.
- Destructive changes: none. The CLI is read-only and uses the local warehouse only.

## Strengths
- Code rules only, with the reasons written in the module, the doc and the tests.
- It is honest about its limits: a title can't prove the form, so the cited seed decides.
- `LIST_SQL` is valid Postgres (`\m`/`\M` under `~*`).

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
All fixed in the second commit, with tests:
- A word anywhere in the title vetoed real meetings that mention a venue, an official or a committee report. Negatives now apply only next to "town meeting".
- `rep\.\b` never matched "Rep. Smith ..." or "Rep. Town Meeting". "Rep." now matches as representative before "town meeting", and as a politician before a name.
- `representative\s+(?!town)\w+` dropped real representative town meetings. It is replaced by the adjacent politician pattern.
- "School Committee - Town Meeting Article 12" and "Town Meeting TV" read as `open`. They are now None.
### 🔵 Nits / suggestions (Minor)
- The abbreviations "ATM 2024" and "STM 2024" read as None. That fits "err toward None". Add them once titles in the warehouse show they are common.
- The SQL's `RTM` match is case-insensitive while the Python one is case-sensitive. The SQL only over-selects, so this is harmless.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/, CLI via `python -m` | ✅ |
| Loguru | ✅ |
| No fabricated data | ✅ no invented towns |
| Docs with the change | ✅ |
| Conventional Commits, branch names issue | ✅ |

## Test Coverage
38 tests, passing locally: open, representative and not-a-town-meeting titles, every reviewed title, and the CLI.

## Verdict
approve-with-nits. Merge once the required checks are green.
