---
pr: 4695
branch: feat/4687-discover-site-offload
title: "feat(discover): add Azure Blob offload design and discover_offload CLI (#4687)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 815a3886477ecdeb6821d0b7827ec5cfe0cc95a4
verdict: approve-with-nits
---

# PR Review: feat(discover): add Azure Blob offload design and discover_offload CLI (#4687)

## Summary
Adds the design page `web_docs/docs/development/discover-site-offload.md` (Blob container `discover-sites`, `todo/<batch>.jsonl` / `done/<batch>.jsonl`, no database in Azure, deterministic BLAKE2b host splitting, YouTube stays local, lease-expiry fallback, and owner approval gate before any cloud run), the offline CLI `packages/scrapers/src/scrapers/youtube/discover_offload.py` (`python -m scrapers.youtube.discover_offload export|import`, dry-run by default), and zero-network/zero-DB unit tests (`test_discover_offload_4687.py`). No Azure deploy, Terraform apply, or paid compute run is included. Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 3 (+484 / -0, excluding bot review file)
- Areas touched: packages/scrapers / web_docs
- Commits: `815a38864` feat(discover): add Azure Blob offload design and discover_offload CLI (#4687)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`, `linked issue`) | Pass |
| Detect Docker-relevant changes | Pass |
| CodeQL (`actions`) | Pass |
| Frontend Build / Documentation Build / Backend Tests / API Types / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (test fixtures use `a.example.gov` / `x.example.gov`).
- **Personal data / Privacy and data ethics:** clean. Enforces `open-navigator` user agent, one request per host, immediate stop on `403`/`429`/`bot_check`, and keeps all YouTube traffic local.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (`import` defaults to dry-run; `--apply` only stamps `site_checked_at` on `ok`/`no_links`).
- **Owner gates:** clean (no Azure deploy, no Terraform apply, no paid run; design doc gates any cloud run on measured cost per 10,000 places, monthly budget, and written owner approval).

## Strengths
- Clean deterministic BLAKE2b host bucketing (`assign_worker`) so one host is never split across local and Azure.
- Strict `outcome` allowlist and `https://` YouTube link filter; `403`/`429`/`bot_check`/`timeout`/`error` never stamp `site_checked_at`.
- Matches `stamp_site_checked` signature in `discover_progress.py:219`.
- Zero overlap with PR #4679, PR #4690, or PR #4694.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/scrapers/src/scrapers/youtube/discover_offload.py:249`: empty `website_url` increments `skipped_invalid` rather than `kept_local` (still excluded from `todo`).
- `discover_offload.py:303`: optional future polish to deduplicate duplicate `jurisdiction_id` lines inside a single `done` file before invoking `on_site_checked`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4687-discover-site-offload` (slug 21 chars <= 40); `Refs #4687`; Jira Attributes table (`OPS` / `OPS-2.1`) |
| Conventional Commits | Yes | `feat(discover): ...` |
| New Python in `packages/` | Yes | `python -m scrapers.youtube.discover_offload export|import` |
| Telemetry and logging | Yes | Uses `loguru` |
| Docs | Yes | Adds `web_docs/docs/development/discover-site-offload.md` with frontmatter |
| Tests | Yes | `pytest` `4 passed`, `ruff` clean |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest packages/scrapers/tests/test_discover_offload_4687.py` (`4 passed in 2.42s`), `ruff check --select F,E9,W6` clean.
- Pending in CI: remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
