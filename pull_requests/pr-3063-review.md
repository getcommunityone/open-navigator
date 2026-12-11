---
pr: 3063
branch: fix/625-gemini-send-once
title: "fix(llm): browser Gemini sends each prompt once and never clicks Stop"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent agent review, no subagent; findings traced and reproduced against the code)
head_sha: 515c2dcd9692b4f490595dd7a6571df6957c7b72
verdict: approve-with-nits
---

# PR Review: fix(llm): browser Gemini sends each prompt once and never clicks Stop

## Summary
The browser Gemini runner used to click Send twice, a second apart. Gemini turns Send into Stop after the first
send, so the second click (or the fallback Enter) aborted the reply. This PR replaces the two blind clicks with
`_submit_prompt_once`: one send, up to 8 s for generation to start, and one retry only if nothing started.
`_click_send_if_present` now never clicks a Stop-labelled control and never presses Enter while a Stop or
Generating control is visible. The fix is correct and small. It is covered by a fake-page test that would fail on
`main`, and the full `llm` suite passes. Two non-blocking gaps remain. A leftover part 1 "thinking" block switches off
the retry for part 2. The live CDP check (Done-when line 3) hasn't been run yet. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 4 (+310 / -10), no generated files
- Areas touched: packages (`llm`), web_docs
- Commits:
  - `515c2dcd9` fix(llm): browser Gemini sends each prompt once and never clicks Stop
  - `67f168e59` docs(pr-3063): auto-write rubric review [skip review] (CI bot; replaced by this file)
- Range reviewed: `8dab56ed0..515c2dcd9`

## CI Status
| Check | Status |
|---|---|
| PR conventions (on 515c2dc) | success |
| Documentation Build (Docusaurus) (on 515c2dc) | success |
| Backend Tests (Python) | in progress when reviewed |
| Frontend Build (TypeScript + Vite) | in progress when reviewed (no frontend files changed) |
| API Types (OpenAPI -> TypeScript) | queued when reviewed (no API files changed) |
| CodeQL (actions) | success; python / js still running |

The bot's review commit `67f168e59` started a new CI run, which was queued when this review was written. Confirm
that every required check is green on the latest head before merging.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. No keys, tokens, cookies or credentialed URLs in the diff.
- Fabricated data in a served path: clean. Nothing in `api/` or `web_app/src/` changed.
- Personal data / privacy and data ethics: clean. This is browser automation of the owner's own Gemini session. It
  doesn't scrape a third-party site, log anyone in, or log personal data.
- Destructive or bulky data changes: clean. No data, cache or warehouse changes.

## Strengths
- The root cause is fixed where it lives. Both send paths (the button click and the Enter fallback) are guarded
  twice: by the chat-panel Stop lookup, and by the matched button's own `aria-label`. That second check catches
  `button.send-button` still matching after it turns into Stop.
- `STOP_CONTROL_SELECTORS` leaves out the `thinking` matcher, so a collapsed part 1 thinking block can't stop the
  part 2 send. `_is_generating` itself is unchanged, so the response waiter behaves as before.
- The fake Gemini page models the real failure: the same element flips Send to Stop, and a second submit aborts.
  The tests check counts of clicks and Enters, not just return values.
- The PR text is honest about what wasn't verified (the live CDP run) and what was left out (overlay dismissal,
  `_error` stubs).
- The narrowed `except` (`playwright.sync_api.Error`) adds no new ruff findings.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **A leftover thinking block switches off the retry for part 2.**
   `packages/llm/src/llm/gemini/browser_policy_analysis.py:984-985`. `_generation_started` uses `_is_generating`,
   which still includes `[class*="thinking" i]`. The PR's own doc says a collapsed part 1 thinking block stays in the
   chat. In that state `_generation_started` is true straight after the part 2 click, whether or not anything
   started. If that click is swallowed, no retry happens, and the waiter sits until timeout. That breaks Done-when
   line 1 ("attempted once unless generation never starts") for part 2.
   - Verified with the PR's own fake page: `FakeGemini(starts=False)` with `_is_generating` patched to `True` gives
     `clicks 1`, `generating False`.
   - The failure is safe: no self-abort, the same timeout as an unanswered send.
   - Fix: test for a start with `_stop_control_visible(page) or _model_response_count(page) > baseline` (Gemini
     shows Stop as soon as a send lands), and add a test for this case.
2. **Done-when line 3 (a live CDP drip finishes part 1) is unverified, and `Closes #625` will close the issue
   anyway.** The PR says this openly, and the fake page reproduces the failure mode. Before merging, the owner or an
   operator should run one part 1 drip over CDP and tick the box. If that can't happen first, switch the PR to
   `Refs #625` so the issue stays open until someone has checked it.

### 🔵 Nits / suggestions (Minor)
1. `browser_policy_analysis.py:121-126`: `STOP_CONTROL_SELECTORS` repeats the last two entries of
   `GENERATING_SELECTORS`. Writing `GENERATING_SELECTORS = ('[class*="thinking" i]', *STOP_CONTROL_SELECTORS)` keeps
   the two from drifting apart.
2. `packages/llm/tests/test_browser_gemini_send_once_625.py:20-27`: the `# fmt: skip` on the constructor and the
   parenthesised assignment with a trailing comment look like formatter leftovers. One plain line each reads better.
3. The issue's Read first names `web_docs/docs/development/browser-gemini-recent-drip.md`, which isn't on `main`
   (it's on the #624 branch). This PR adds its own page instead. Once #624 lands, link the two pages to each other.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/625-gemini-send-once`; `Closes #625`; the issue has Problem, Done when, Contract, Read first and the Attributes table (story #624) |
| Conventional Commits | Yes | `fix(llm): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Change is in `packages/llm`; nothing in `scripts/` |
| dbt for transformations | n/a | No SQL or transformation logic |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | n/a | No UI |
| Match evidence on filtered tiles | n/a | No UI |
| Docs | Yes | New `web_docs/docs/development/browser-gemini-send-once.md` (kebab-case, frontmatter), added to the sidebar; Docusaurus build green |
| Telemetry and logging | Yes | `loguru` `logger.info` / `logger.warning`; the log lines in the doc match the code |
| Tests | Yes | 8 new tests; all fail on `main` (`_submit_prompt_once` doesn't exist there, and the old path double-clicks) |
| Shared libraries | Yes | Full `llm` package suite and a root dependent run locally (below) |

## Test Coverage
Covered:
- one click when generation starts;
- a new model reply counts as started;
- exactly one retry when nothing starts;
- no click and no Enter while Stop is visible;
- a Stop-labelled send match is left alone even when the panel lookup misses it;
- Enter only when there's no button and nothing is generating;
- a leftover thinking block doesn't block the send;
- `_send_prompt_on_page` routes through `_submit_prompt_once`.

Not covered: the part 2 retry with a leftover thinking block (finding 1), and any real-browser run.

Run locally in `/home/developer/projects/on-625`:
- `PYTHONPATH=packages/llm/src .venv/bin/python -m pytest packages/llm/tests/test_browser_gemini_send_once_625.py`: 8 passed.
- `PYTHONPATH=packages/llm/src:. .venv/bin/python -m pytest packages/llm/tests`: 797 passed.
- `pytest tests/test_batch_job_days_window_2988.py` (root dependent that imports the module): 13 passed.
- Not run: `tests/db/test_fetch_videos_untyped_meetings_627.py`, which needs a live database. This review makes no
  database connections.
- `ruff check` on the test file: clean. `ruff format --check` on the test file: clean.
- `ruff check` on the module: 115 lines of output on both the branch and `main`, so nothing new.
- No live CDP run against gemini.google.com (this review makes no network fetches outside GitHub).

## Verdict
**approve-with-nits.** Nothing blocks. Before merging:
- run one live part 1 drip over CDP to tick Done-when line 3, or switch to `Refs #625`;
- preferably, make `_generation_started` use the Stop-control check so the part 2 retry works (finding 1).
