---
pr: 3224
branch: fix/3222-genai-client-kept
title: "fix(llm): keep the Gemini client alive for the OpenPublica audio upload (#3222)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (a 10-line fix; read and traced directly)
verdict: approve
---

# PR Review: fix(llm): keep the Gemini client alive for the OpenPublica audio upload (#3222)

## Summary
`_genai_files` returned `genai.Client(api_key=key).files`. Once that line finished, nothing referenced the client, so it
was garbage-collected, and `Client.__del__` (google-genai 2.7.0, `client.py:685`) closed the HTTP client that the files
module still used. That broke the first paid OpenPublica run at its first upload (`$0`, nothing sent). The fix keeps one
client per key in a module dict. A regression test reproduces the exact error without the fix. Approve.

## Scope of Change
- Files changed: 2 (+38 / -1)
- Areas touched: packages (llm)
- Commits: f29bd7a17 fix(llm): keep the Gemini client alive for the OpenPublica audio upload (#3222)
- Range reviewed: `1e47a689e..f29bd7a17`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at writing; merge waits for green |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The API key is kept only as a dict key in process memory, the same as the client already held it. Nothing is
logged or written.

## Strengths
- The test's fake client copies the real ownership (a weak link from `files` back to the client) and fails with the real
  message when the fix is stashed.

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
| Issue first | yes | #3222 has all four parts; `Closes #3222` |
| Conventional Commits | yes | |
| New Python in `packages/` | yes | |
| Tests | yes | Regression test fails before the fix |
| Shared libraries | yes | `pytest packages/llm/src/llm/gemini/tests/`: 307 passed |
| Telemetry and logging | n/a | |

## Test Coverage
`pytest packages/llm/src/llm/gemini/tests/` 307 passed; ruff clean; the new test fails without the fix.

## Verdict
Approve. Merge when required CI is green.
