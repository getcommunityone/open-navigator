---
pr: 3609
branch: fix/3573-vpn-guard-cli-json
title: "fix(scrapers): keep vpn_guard status JSON on one stdout line"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (Grok), after the github-actions stub
head_sha: 8fb9f5ec707a0c3688b26829560e716c51d89b13
verdict: approve
---

# PR Review: fix(scrapers): keep vpn_guard status JSON on one stdout line

## Summary

`scrapers.youtube.vpn_guard.main` prints one JSON status object on stdout and writes its human notes to stderr. A stdout log sink left by `core_lib.logging.setup_logging` was appending a second line, so `json.loads` of the CLI's stdout failed after the core-lib and ingestion suites (#3573). The two CLI tests now install that kind of sink and still parse one object. The change matches the issue contract (no new names). Verdict: approve.

## Scope of Change

- Files changed: 2 (+29 / -6), plus this review file
- Areas touched: packages
- Commits: `4ccf3bff2` fix(scrapers): keep vpn_guard status JSON on one stdout line; `8fb9f5ec7` docs(pr-3609): auto-write rubric review [skip review]
- Range reviewed: `dfe7c79dc..4ccf3bff2` (the code). The review commit does not change behaviour.

## CI Status

On `8fb9f5ec7` (latest when this review was written):

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| Docker Build Test | skipping (no Docker files) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No keys, tokens, cookies, or credentialed URLs in the diff.
- Fabricated data in a served path: clean. Test IPs (`136.239.x.x`, `eth2`) are the file's existing fixtures, not served numbers.
- Personal data: clean. Status IPs stay masked via `mask_ip` before they are printed. The stderr note uses `_error()`, which already masks both IPs.
- Destructive data changes: clean. No cache, warehouse, or branch deletion.

## Strengths

- The fix is in the CLI, so a leftover process-wide sink cannot break the JSON contract. The regression test installs a stdout sink rather than hoping test order stays lucky.
- `require_vpn` and the rest of the module still log with loguru. Only the status command's three notes moved to stderr, which is what keeps stdout to one JSON object.
- The down-path test still checks that the VPN-off reason reaches stderr.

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
| Issue first | yes | Branch `fix/3573-vpn-guard-cli-json`. PR body says `Closes #3573`. Issue has Problem, Done when, Contract, Read first. |
| Conventional Commits | yes | `fix(scrapers): ...` |
| No fabricated data | yes | Scan clean |
| New Python in `packages/` | yes | No `scripts/` files |
| dbt for transformations | yes | Not a SQL change |
| Naming | yes | No new columns |
| Keys | yes | No public model |
| Calendar years | yes | Not touched |
| Scope label matches filter | yes | Not a browse/search surface |
| Match evidence on filtered tiles | yes | Not a filtered tile |
| Docs | yes | JSON-on-stdout contract is unchanged; no governed page describes the log format of this command |
| Telemetry and logging | yes | Library paths still use loguru. The status CLI writes notes to stderr so they cannot join the JSON document |
| Tests | yes | Both CLI tests fail on the old `main()` when a stdout sink is installed |
| Shared libraries | yes | `packages/scrapers` tests and the core-lib + ingestion suites were run |

## Test Coverage

- `packages/scrapers/tests/test_youtube_vpn_guard.py`: 49 passed (the two CLI tests install a stdout log sink).
- `pytest packages/core-lib/tests packages/scrapers/tests packages/ingestion/tests`: 2520 passed, 3 skipped, locally, which is the run named in the issue.
- `ruff check` on the two files: the `UP045` / `I001` findings are the same ones already on `main`. No new findings.
- CI Backend Tests passed on `8fb9f5ec7`.

## Verdict

approve. Nothing to change before merge.
