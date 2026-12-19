---
pr: 4708
branch: feat/4448-civicplus-sweep
title: "feat(scrapers): add CivicPlus Agenda Center vendor sweep (#4448)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 31f6201c75f8a2a32f0982d87e35e62b57417119
verdict: approve-with-nits
---

# PR Review: feat(scrapers): add CivicPlus Agenda Center vendor sweep (#4448)

## Summary
Adds `--vendor civicplus_agenda_center` to `packages/scrapers/src/scrapers/discovery/vendor_sweep.py` (with backwards-compatible optional `website_url` on `Place` in `municode_sweep.py`), probing `https://<website_host>/AgendaCenter` with `robots_per_host=True`, social-host skipping, and CivicPlus marker verification (rejecting 404s, redirects, and soft-404s). Updates `vendor-portal-sweeps.md` (noting NovusAGENDA remains dropped per `#3237`) and adds unit tests (`24 passed`). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 4 (+155 / -6)
- Areas touched: packages/scrapers / web_docs
- Commits: `31f6201c7` feat(scrapers): add CivicPlus Agenda Center vendor sweep (#4448)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (mocked HTML fixtures; honestly notes `--limit 50 --dry-run` on non-VPN egress still pending).
- **Personal data / Privacy and data ethics:** clean. Checks each host's `robots.txt` first (`robots_per_host=True`), stops immediately on HTTP 403/429.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Backwards-compatible `website_url` addition on `Place` and 6-tuple fallback in `load_places`.
- Strict CivicPlus AgendaCenter markup confirmation rejects soft-404s, 404s, and 3xx redirects.
- Zero overlap with open PRs `#4699` and `#4707`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- `packages/scrapers/src/scrapers/discovery/vendor_sweep.py:215`: wrap `httpx.URL(...)` in `try: ... except httpx.InvalidURL: return []` so a malformed `website_url` row cannot crash a sweep. **(Addressed in follow-up commit.)**

### 🔵 Nits / suggestions (Minor)
- `vendor_sweep.py:219`: subdomain suffix check omits `youtube.com` and `nextdoor.com` (present in `_SKIP_OWN_SITE_HOSTS`). **(Addressed in follow-up commit.)**

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4448-civicplus-sweep` (slug 15 chars <= 40); `Refs #4448`; Jira Attributes table (`SRC` / `SRC-13.1`) |
| Conventional Commits | Yes | `feat(scrapers): ...` |
| Scraping rules | Yes | `robots_per_host=True`; stops on 403/429 |
| Docs | Yes | Updates `web_docs/docs/development/vendor-portal-sweeps.md` |
| Tests | Yes | `pytest` `24 passed`, `ruff` clean |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest packages/scrapers/tests/test_vendor_sweep_civicplus_4448.py packages/scrapers/tests/test_vendor_sweep_4448.py` (`24 passed`), `ruff` clean.
- Pending: CI checks green, and non-VPN `--limit 50 --dry-run` timing before any full sweep.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
