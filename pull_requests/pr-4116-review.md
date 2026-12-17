---
pr: 4116
branch: fix/4093-hide-real-api-keys
title: "fix(llm): keep real API keys out of the test suite"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (this session), after the automated stub
verdict: approve-with-nits
---

# PR Review: keep real API keys out of the test suite

## Summary
Each test under `packages/llm/tests` now runs with model-provider keys removed from the environment and restored afterwards, so a key an earlier test loaded from `.env` cannot join a later key pool. A failure report replaces a remembered key value with `[redacted]`. The dotenv CLI check compares the key name and tier in the assertion and reports a value mismatch without the value. `python -m pytest packages/llm` passed locally (1866 passed, 1 skipped). This replaces the automated stub on the same file. Verdict is approve-with-nits: the behaviour is covered and no secret is in the diff.

## Scope of Change
- Files changed: 4 (+191 / -9), plus this review
- Areas touched: packages/llm tests, web_docs
- Commits: fa0789fd4 fix(llm): keep real API keys out of the test suite
- Range reviewed: `880c64463..fa0789fd4`

## CI Status
Looked at once, on `fa0789fd4`, before the review commits. Required checks were still running.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | in progress |
| Documentation Build (Docusaurus) | queued |
| Backend Tests (Python) | in progress |
| API Types (OpenAPI -> TypeScript) | in progress |
| PR conventions | not reported yet |
| Write pull_requests/pr-N-review.md | in progress on that commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The diff names env vars and a fake planted value `AIzaSyPLANTED91VALUE0123456789ab` used only inside a test. No `.env` contents, tokens, or live keys.
- Fabricated data: clean. No civic, budget, or vote figures.
- Personal data: clean. No address, email, or person tied to a record.
- Destructive: clean. Tests only; environment changes are restored by `monkeypatch`.

## Strengths
- The isolation lives in the suite `conftest.py`, so every test in that directory starts without provider keys, including Gemini keys past number 10.
- The key-pool assertion that used to print `KeyRef.value` no longer puts the value in the assertion text.
- The full `packages/llm` suite, the run that was failing four tests on a machine with a filled-in `.env`, passed after the change.

## Findings
### Blocking
None.

### Should fix
None.

### Nits
- `packages/llm/tests/test_provider_keys_hidden_4093.py` loads `conftest.py` a second time with `importlib` to call the redaction helper. That works (the suite passed) and does not register a second pytest plugin. A later edit could export the helper from a normal module if the double load gets in the way.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/4093-hide-real-api-keys`. PR body says `Closes #4093`. Issue has Problem, Done when, Contract, Read first, and `Story:`. |
| Conventional Commits | Yes | `fix(llm): keep real API keys out of the test suite` |
| No fabricated data | Yes | See scans |
| New Python in `packages/` | Yes | Test helper stays in `packages/llm/tests/`. Nothing added under `scripts/`. |
| dbt for transformations | Yes | No SQL |
| Naming | Yes | No new warehouse columns |
| Keys | Yes | No new served table |
| Calendar years | Yes | Not touched |
| Scope label matches filter | Yes | No UI filter |
| Match evidence on filtered tiles | Yes | Not a search surface |
| Docs | Yes | `web_docs/docs/development/gemini-keys.md` |
| Telemetry and logging | Yes | No new service logging. Failure text is redacted rather than logged. |
| Tests | Yes | New regression test plus the previously failing key-pool file. Full `packages/llm` suite: 1866 passed, 1 skipped. `ruff check` on the changed test files passed. |
| Shared libraries | Yes | `packages/llm` tests run. No library source change for dependents to rebuild. |

## Test Coverage
- `test_provider_keys_from_the_environment_are_hidden` fails if a provider key is still visible during a test.
- `test_clearing_a_provider_key_removes_it_and_a_report_hides_the_value` checks removal and `[redacted]`.
- `test_the_cli_loads_a_key_from_dotenv` still checks the fake dotenv key without printing a value on failure.
- Local: `ruff check` on the three Python files; `python -m pytest packages/llm` (1866 passed, 1 skipped). No frontend typecheck and no dbt run: no frontend or dbt files changed.

## Verdict
approve-with-nits. Nothing must change before merge. The nit can stay.
