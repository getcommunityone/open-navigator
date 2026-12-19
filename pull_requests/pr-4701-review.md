---
pr: 4701
branch: feat/4575-boardbook-eboard
title: "feat(scrapers): add BoardBook and eBoard school board readers (#4575)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 9af9c3fd6a20fe422f18edd43866868841d59bec
verdict: approve-with-nits
---

# PR Review: feat(scrapers): add BoardBook and eBoard school board readers (#4575)

## Summary
Adds `scrapers.platforms.boardbook` (`meetings.boardbook.org`) and `scrapers.platforms.eboard` (`simbli.eboardsolutions.com`) for owner-approved public school board meeting listings (#4681 / PR #4682). Wires both into `doctext.PLATFORMS`, `discover.py`, `run.py`, dbt `accepted_values`, `place_platform_meeting.sql`, `meeting-platform-readers.md`, and saved-HTML snippet tests (`14 passed`, `193 passed` existing platform tests). Keeps `Refs #4575` until the full bronze load and downstream text/upcoming checks run. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 10 (+539 / -5, excluding bot review file)
- Areas touched: packages/scrapers / dbt_project / web_docs
- Commits: `9af9c3fd6` feat(scrapers): add BoardBook and eBoard school board readers (#4575)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| Detect Docker-relevant changes | Pass |
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (tests use saved real public HTML snippets; 10/10 polite timing run posted on `#4575`).
- **Personal data / Privacy and data ethics:** clean. Public board meeting metadata and allowed public agenda/minutes/notice URLs only; no closed-session files, no student/minor names, no login. BoardBook strictly blocks disallowed `robots.txt` paths; eBoard filters to published meetings (`status == "1"`) and `PUBLISHED` minutes only; sequential `PoliteClient`.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Strict `robots.txt` allowlist in `boardbook._allowed_url()` (never emits or requests disallowed download/viewer/book/projector/search endpoints).
- Clean published-only filtering in `eboard.parse_meetings()` and policy-path exclusion in `discover.load_survey_rows()`.
- Matches `#4575`'s Contract across `doctext.PLATFORMS`, `run.py`, and dbt `accepted_values`.
- Zero overlap with PR #4699 or PR #4700.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/scrapers/src/scrapers/platforms/boardbook.py:410`: `Meeting Type:\s*(.+)$` reads to the end of flattened cell text; fine while it is the final field.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4575-boardbook-eboard` (slug 16 chars <= 40); `Refs #4575`; Jira Attributes table (`SRC` / `SRC-3.1`) |
| Conventional Commits | Yes | `feat(scrapers): ...` |
| New Python in `packages/` | Yes | `python -m scrapers.platforms.run --boardbook-org | --eboard-site` |
| Scraping & owner approval | Yes | Owner yes recorded (`#4681` / PR `#4682`); polite sequential `PoliteClient`; `robots.txt` enforced |
| Docs | Yes | Updates `web_docs/docs/development/meeting-platform-readers.md` |
| Tests | Yes | `pytest` `14 passed` (`test_boardbook_eboard_4575.py`) + `193 passed` existing platform tests; `dbt parse` exit 0 |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest packages/scrapers/tests/test_boardbook_eboard_4575.py` (`14 passed`), existing platform tests (`193 passed, 1 skipped`), `ruff` clean, `dbt parse --no-partial-parse` exit 0, 10/10 polite live timing check per platform posted on `#4575`.
- Pending in CI: remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
