---
pr: 4964
branch: feat/4944-self-hosted-ntfy
title: "feat(ops): self-host ntfy on this machine for owner alerts, reached over Tailscale"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
head_sha: e12ba51b4b5ba1ba70a8b937b3dbf184547b2873
verdict: approve-with-nits
---

# PR Review: feat(ops): self-host ntfy on this machine for owner alerts, reached over Tailscale

## Summary

Adds a systemd user unit (`ntfy-server.service`), read-only ntfy configuration (`ntfy-server.yml`), unit tests (`test_ntfy_server_4944.py`), and setup/rollback documentation in `web_docs/docs/development/job-alerts.md` to self-host ntfy v2.38.4 on `127.0.0.1:8095` behind `tailscale serve`. All four scans are clean, local pytest (23 passed) and `ruff check` pass, and the config enforces deny-all auth, disabled signup, pinned image version, loopback-only publishing, and no relay through `ntfy.sh`. Verdict: **approve-with-nits** (one minor optional-env-file observation).

## Scope of Change

- Files changed: 4 (+162 / -2, excluding generated files and review file)
  - `packages/core-lib/systemd/ntfy-server.service`
  - `packages/core-lib/systemd/ntfy-server.yml`
  - `packages/core-lib/tests/test_ntfy_server_4944.py`
  - `web_docs/docs/development/job-alerts.md`
- Areas touched: packages / web_docs
- Commits:
  - `e12ba51b4` `feat(ops): self-host ntfy on this machine for owner alerts, reached over Tailscale`
- Range reviewed: `c9db7ce6a..e12ba51b4`

## CI Status

| Check | Status |
|---|---|
| PR conventions (linked issue) | pass |
| Trusted author | pass |
| Detect Docker-relevant changes | pass |
| Write pull_requests/pr-N-review.md | pass |
| Frontend Build (TypeScript + Vite) | skipped (no frontend changes) |
| Documentation Build (Docusaurus) | pending on new head (in progress on `3fbb84491`) |
| Backend Tests (Python) | pending on new head (in progress on `3fbb84491`) |
| API Types (OpenAPI -> TypeScript) | pending on new head (in progress on `3fbb84491`) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets / credentials:** clean. No tokens (`tk_`), passwords, API keys, `.env` values, or credentialed URLs in the diff. Secrets live in `~/.config/open-navigator/ntfy/logins.env` outside git.
- **Fabricated data:** clean. No changes under `api/` or `web_app/src/`.
- **Personal data / privacy and data ethics:** clean. Loopback-only (`127.0.0.1:8095`), deny-all auth, signup disabled, no `upstream-base-url` relay to `ntfy.sh`.
- **Nonprofit and neutral:** clean (internal ops/alerting infrastructure only).
- **Destructive or bulky data changes:** clean. Only 4 small text files added/updated.

## Strengths

- Minimal, focused change matching the updated #4944 contract (port `127.0.0.1:8095`, `NTFY_BASE_URL` from `server.env`, data under `~/.local/share/open-navigator/ntfy`).
- Security defaults are solid: pinned `binwiederhier/ntfy:v2.38.4`, loopback-only publish, read-only config mount, `auth-default-access: deny-all`, `enable-signup: false`, `behind-proxy: true`.
- Unit tests lock in the security invariants (loopback, pinned tag, deny-all, no relay, no secrets in git, external data/base URL).
- `core_lib.systemd_units` naturally treats `ntfy-server.service` as a standing service (`[Install]`, no timer), so it is installed only by name and not started unexpectedly.
- Clear setup, check, stop, and rollback instructions in `job-alerts.md`.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `packages/core-lib/systemd/ntfy-server.service:13`: `EnvironmentFile=-%h/.config/open-navigator/ntfy/server.env` uses the optional `-` prefix, so if `server.env` is absent systemd passes an empty `NTFY_BASE_URL` instead of failing immediately. Acceptable since the docs instruct creating `server.env` before enabling the unit; removing `-` would make a missing `server.env` fail loudly.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `feat/4944-self-hosted-ntfy`, PR says `Closes #4944`, issue has all four parts plus dated contract update. |
| Conventional Commits | yes | `feat(ops): self-host ntfy on this machine for owner alerts, reached over Tailscale`. |
| No fabricated data | yes | Clean scan. |
| New Python in `packages/` | yes | Only a test file added in `packages/core-lib/tests/`. |
| dbt for transformations | n/a | No SQL/dbt changes. |
| Docs | yes | Updated `web_docs/docs/development/job-alerts.md`. |
| Tests | yes | `test_ntfy_server_4944.py` covers all key config/unit invariants. |
| Shared libraries | yes | `core-lib` ntfy and systemd_units tests pass locally. |

## Test Coverage

- Run locally on worktree `feat/4944-self-hosted-ntfy`:
  - `.venv/bin/pytest packages/core-lib/tests/test_ntfy_server_4944.py packages/core-lib/tests/test_*ntfy*.py packages/core-lib/tests/test_*systemd*.py -q` → **23 passed** (0.29s).
  - `.venv/bin/ruff check packages/core-lib/tests/test_ntfy_server_4944.py` → **All checks passed!**

## Verdict

**approve-with-nits** — Safe to merge once the required CI checks pass on the latest commit.
