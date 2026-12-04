---
pr: 1754
branch: fix/1753-start-all-test-session
title: "fix(dev): the start script's tests no longer end the real tmux session"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Code)
head_sha: 52f3554d
verdict: approve-with-nits
---

# PR Review: fix(dev): the start script's tests no longer end the real tmux session

## Summary

Running the root tests on a developer's machine ended their running `open-navigator` tmux session, and with it the
local API, web app and docs. `start-all.sh` ends an old session of that name before it starts, and its test ran a
copy of the script with the real `tmux` on `PATH`. The PR makes the session name settable, gives the test its own
name, and puts a stand-in `tmux` first on the test's `PATH`. The author of the change wrote this review; no second
reader looked at it. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 3, plus this review file
- Areas touched: `start-all.sh`, root tests, web_docs
- Commits:
  - `52f3554d` fix(dev): the start script's tests no longer end the real tmux session
  - `fa8566c4` docs(pr-1754): auto-write rubric review [skip review] (replaced by this file)
- Range reviewed: `f8b337b8..52f3554d`

## CI Status

Read on `fa8566c4`. The checks run again on the commit that adds this file, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pending when read |
| Frontend Build (TypeScript + Vite) | pending when read |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The repo's secret and private-key hooks passed on the commit.
- Fabricated data in a served path: clean. No served path changes.
- Personal data: clean.
- Privacy and data ethics: clean.
- Destructive or bulky data changes: clean. The change removes a way to stop running services by accident.

## Strengths

- The script's behaviour when run by hand is unchanged: one variable with the old value as its default.
- The stand-in `tmux` protects the real session twice over: the test names its own session, and even a call that
  named the real one would reach no tmux server.
- The new test states the whole contract in one line: the only call is `kill-session` on the test's own name.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`stop-all.sh:24` still names `open-navigator` directly.** A session started under another name is not ended by
   it. No test runs `stop-all.sh`, and the variable exists for tests, so this is left as it is.
2. **`tests/test_start_all_787.py`, `test_the_session_name_defaults_to_open_navigator`** is only safe because the
   stand-in `tmux` is first on `PATH`. The fixture's comment says why the stand-in is there; anyone removing it
   would have to remove that comment too.
3. **The issue's first "Done when" line changed.** It asked that a no-tmux run never call `tmux`. Ending an old
   session is deliberate in both modes, so the line was changed in a dated note on #1753 and the docs page now
   says what the script does.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1753-start-all-test-session`; `Closes #1753`; four parts present |
| Conventional Commits | Yes | Agent commit carries the co-author trailer |
| No fabricated data | n/a | |
| New Python in `packages/` | n/a | Test code in the root `tests/` folder, beside the test it changes |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `web_docs/docs/development/start-all.md` names `START_ALL_SESSION` and the both-modes behaviour |
| Telemetry and logging | n/a | |
| Tests | Yes | The new test failed first: `'kill-session -t open-navigator' != 'kill-session -t start-all-test-<pid>'` |
| Shared libraries | n/a | |

## Test Coverage

Tested: a sandboxed run calls `tmux` once, on its own session name; without the variable the name is
`open-navigator`. The file's nine tests passed twice with the real session running, and its four windows and the
API were still there afterwards.

Not tested: `./start-all.sh` by hand in tmux mode after the change. The default is unchanged.

## Verdict

**approve-with-nits.** Nothing blocks the merge.
