---
pr: 2227
branch: feat/2221-claude-ant-profile
title: "feat(llm): Claude calls use the ant auth login profile when ANTHROPIC_API_KEY is unset"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: general-purpose subagent (Sonnet, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(llm): Claude calls use the ant auth login profile when ANTHROPIC_API_KEY is unset

## Summary
Lets the Claude light tier (`claude-haiku-5-5`) and the meeting chat run on an `ant auth login` profile when `ANTHROPIC_API_KEY` is unset. A new helper, `claude_credentials_available()`, mirrors the SDK's credential chain: key, then auth token, then the active profile's credentials file. The light tier builds a zero-argument client when there's no key. The chat's setup check counts the profile. A set key is still passed explicitly, so production is unchanged. Tests isolate the ant config folder. The reviewer confirmed that the profile resolution matches the installed SDK 2.14. The remaining nits are edge cases, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 6 (+104 / -17, excluding the review file)
- Areas touched: packages (llm), api, tests, web_docs
- Commits:
  - ff2ce116 feat(llm): Claude calls use the ant auth login profile when ANTHROPIC_API_KEY is unset
  - ff9009b9 docs(pr-2227): auto-write rubric review [skip review]
- Range reviewed: `origin/main...ff2ce116`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| PR conventions | pass |
| CodeQL | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The helper checks that a credentials file exists and never opens it. No key or token appears in the diff. The pre-commit secret hooks passed.
- **Fabricated data:** clean. There's no data in the change.
- **Personal data / privacy:** clean.
- **Destructive data changes:** clean.

## Strengths
- It follows the SDK's own resolution order (`ANTHROPIC_PROFILE`, then `active_config`, then `default`, under `$ANTHROPIC_CONFIG_DIR`). The reviewer checked this against `anthropic/_constants.py` and `_chain.py`.
- It still fails before any request when no credential exists, and the message names both options.
- Every test that needs "no credential" points `ANTHROPIC_CONFIG_DIR` at an empty temporary folder, so a developer's real profile can't make a test pass.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. `packages/llm/src/llm/claude/text_client.py`, `claude_credentials_available`: it strips whitespace from `ANTHROPIC_API_KEY`, and the SDK doesn't. With a whitespace-only key and a profile on disk, the helper says True, but the SDK would send the blank key and fail authentication. Only a broken `.env` reaches this, and the error is the SDK's own `AuthenticationError`.
2. Same function: it calls `expanduser()` on `ANTHROPIC_CONFIG_DIR`, and the SDK doesn't. A `~`-prefixed value would count here but not in the SDK. Unlikely in practice.
3. Native Windows (`%APPDATA%\Anthropic`) isn't handled. The repo runs on Linux and WSL, so this has no effect today.

All three were verified by the reviewer against the SDK source. None changes behaviour on this machine or in production, where the key path is unchanged.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #2221 has all four parts; branch `feat/2221-claude-ant-profile`; body says `Closes #2221` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | Helper lives in `packages/llm` |
| Telemetry and logging | n/a | No new logging; credential values never logged |
| Docs | Yes | `meeting-chat-model.md` updated in the same PR |
| Tests | Yes | Five new or updated tests; each would fail on `main` |
| Shared libraries | Yes | Whole `packages/llm/tests` suite plus `tests/test_chat_meetings.py` run: 755 passed |

## Test Coverage
New or updated tests cover:
- the profile is used without a key;
- a set key is still passed to the client;
- with neither, it fails before any request;
- the chat counts the profile;
- a named profile with no file doesn't count.

Run locally:
- `pytest packages/llm/tests tests/test_chat_meetings.py`: 755 passed.
- One live `claude-haiku-5-5` call through a zero-argument client with the key unset: `end_turn`.
- `ruff check`: no new findings compared with `main`.

## Verdict
**approve-with-nits.** Nothing blocks. The nits are edge cases that don't affect this machine or production.
