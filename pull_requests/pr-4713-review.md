---
pr: 4713
branch: feat/4342-sync-changed-only
title: "feat(hosting): add --changed-only and --max-upload-mb to sync_public_to_neon (#4342)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 1ec1694e97263aaf063fe8554ef3b87b2b137752
verdict: approve-with-nits
---

# PR Review: feat(hosting): add --changed-only and --max-upload-mb to sync_public_to_neon (#4342)

## Summary
Adds `--changed-only` (SHA-256 COPY-stream fingerprinting saved atomically per target in `data/cache/publish_fingerprints_<target>.json`, zero row data), `--fingerprint-file`, `--max-upload-mb` (rejects `<= 0` with exit `2`; stops before uploading past the cap and exits `6`), enhanced `--dry-run` size/cap reporting, and MiB sent/skipped summary logging to `packages/hosting/src/hosting/neon/sync_public_to_neon.py`. Preserves `_copy_one(...) -> int` compatibility via `_copy_one_detailed(...) -> CopyResult`, updates `web_docs/docs/deployment/lakebase-production.md`, and adds unit tests (`43 passed` across hosting sync suites). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 3 (+495 / -17)
- Areas touched: packages/hosting / web_docs
- Commits: `1ec1694e9` feat(hosting): add --changed-only and --max-upload-mb to sync_public_to_neon (#4342)

## CI Status
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`) | Pass |
| Frontend Build / Documentation Build / Backend Tests / API Types / PR conventions (`linked issue`) / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean.
- **Personal data / Privacy and data ethics:** clean (fingerprint JSON stores only `sha256`, `bytes`, `rows`, `published_at` — zero row data).
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (atomic `mkstemp` + `os.replace`; never deletes `data/cache/`; target untouched on `UploadLimitReached`).

## Strengths
- Clean backward-compatible split between `_copy_one(...) -> int` and `_copy_one_detailed(...) -> CopyResult`.
- Atomic per-table fingerprint persistence survives mid-run failures cleanly.
- Clear exit codes (`2` for invalid cap, `6` for cap hit) and accurate MiB sent/skipped reporting.
- Zero overlap with open PRs `#4711` and `#4712`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/hosting/src/hosting/neon/sync_public_to_neon.py`: `save_fingerprints` ran before `add_warehouse_keys`; **addressed in follow-up commit** by moving it after `add_warehouse_keys`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4342-sync-changed-only` (slug 17 chars <= 40); `Refs #4342`; Jira Attributes table (`OPS` / `OPS-2.1`); dated Contract note on `#4342` |
| Conventional Commits | Yes | `feat(hosting): ...` |
| Telemetry and logging | Yes | Uses `loguru` |
| Docs | Yes | Updates `web_docs/docs/deployment/lakebase-production.md` |
| Tests | Yes | `pytest` `43 passed`, `ruff` clean on new test file |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Reported locally: `pytest` across 4 hosting sync test suites (`43 passed`), `ruff` clean on `test_sync_changed_only_4342.py`.
- Pending in CI: remaining required checks.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit.
