---
pr: 5975
head_sha: 86076375aa9e3d91357f72b192871e4d112d670f
branch: fix/5974-side-reasons-max-tokens
title: "fix(llm): raise side_reasons MAX_OUTPUT_TOKENS to 1600 for Haiku 5.5 thinking (#5974)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: research-subagent (independent read-only review)
verdict: approve-with-nits
---

# PR Review: fix(llm): raise side_reasons MAX_OUTPUT_TOKENS to 1600 for Haiku 5.5 thinking (#5974)

## Summary
Raises `MAX_OUTPUT_TOKENS` from `600` to `1600` and `TYPICAL_OUTPUT_TOKENS` from `170` to `550` in `packages/llm/src/llm/claude/side_reasons.py`, and adds a regression test (`test_max_output_tokens_leaves_room_for_haiku_thinking`) asserting `sr.MAX_OUTPUT_TOKENS >= 1200`. Every internal consumer of both constants in `side_reasons.py` (`worst_case_usd`, `expected_usd`, `call_tagger`, `PendingRequests` reservation, and fallback cost estimate) reads them dynamically, `call_claude_analysis` passes `max_tokens` through unchanged (cap is `128_000`), and `CLASSIFIER_VERSION` rightly stays `"side-reasons-v2"` so already-tagged sides are not re-billed. Local verification with the worktree explicitly on `PYTHONPATH` passed all 23 tests in `test_side_reasons.py`, both dependent test suites (`test_eval_suite_5606.py`: 18/18; `test_meeting_digest_3556.py`: 35/35), and full `ruff check` on both changed files. Verdict is **approve-with-nits**: no blocking defects, one non-blocking doc/example drift (`side-reasons.md` and docstring `--cap-usd` guidance), and two minor nits; wait for pending GitHub required checks on the latest PR head to turn green before merging.

## Scope of Change
- Files changed: 2 (+9 / -3, excluding generated files)
- Areas touched: packages (`packages/llm`)
- Commits: `86076375aa9e3d91357f72b192871e4d112d670f` fix(llm): raise side_reasons MAX_OUTPUT_TOKENS to 1600 for Haiku 5.5 thinking (#5974)
- Range reviewed: `407e2dba2eb09d163482421a5ef3c8abadcfb769..86076375aa9e3d91357f72b192871e4d112d670f`

## CI Status
Snapshot taken while checks were still running. Note that GitHub Actions pushed `be328423d12a00313ec9b5051025150aa736e727` (`docs(pr-5975): auto-write rubric review [skip review]`) on top of `86076375aa9e3d91357f72b192871e4d112d670f`; status below is the latest rollup observed on PR #5975 (`be328423d12a00313ec9b5051025150aa736e727`):

| Check | Status |
|---|---|
| `PR conventions/PR conventions (linked issue)` | SUCCESS (9s) |
| `PR conventions/Write pull_requests/pr-N-review.md` | SUCCESS (3s) |
| `Trusted author/Trusted author` | SUCCESS (4s) |
| `CI - Build & Test/Detect Docker-relevant changes` | SUCCESS (9s) |
| `CI - Build & Test/Frontend Build (TypeScript + Vite)` | SKIPPED |
| `CI - Build & Test/Documentation Build (Docusaurus)` | SKIPPED |
| `CI - Build & Test/Backend Tests (Python)` | PENDING / QUEUED (required — wait for green) |
| `CI - Build & Test/API Types (OpenAPI -> TypeScript)` | PENDING / QUEUED (required — wait for green) |
| `LLM Evals (Prompt & Quality Gate)/Unified Eval Gate & Golden Tests` | IN_PROGRESS |
| `CodeQL` (`actions`, `javascript-typescript`, `python`) | IN_PROGRESS |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No API keys, tokens, passwords, credentialed URLs, `.env` values, or cookies in the diff.
- **Fabricated data in a served path:** clean. `side_reasons.py` is an offline CLI tagger (not `api/` or `web_app/src/`). `1600` is an API `max_tokens` cap and `550` is a dry-run cost estimate parameter.
- **Personal data:** clean. No personal data stored, logged, or exposed.
- **Privacy and data ethics (`#1080`):** clean. Speaker filtering, prompt instructions, and `frame_text` redaction are unchanged.
- **Nonprofit and neutral (`#4310`, `#4493`):** clean. Prompt text, labels, and neutrality rules are unchanged.
- **Content safety (`#4997`):** clean. No new third-party ingestion path or filter removal.
- **Destructive or bulky data changes:** clean. No `data/cache/` deletions, raw data dumps, or out-of-dbt table changes.

## Strengths
- Minimal, surgical fix (+9 / -3 across 2 files) addressing the exact root cause (`ClaudeTruncatedError` at `max_tokens=600` with Haiku 5.5 adaptive thinking inside `max_tokens`).
- Correctly leaves `CLASSIFIER_VERSION = "side-reasons-v2"` unchanged because prompt text and JSON schema are untouched, avoiding re-billing already-tagged sides.
- Every downstream cost reservation and API call inside `side_reasons.py` (`lines 578, 586, 664, 682, 852`) references `MAX_OUTPUT_TOKENS` / `TYPICAL_OUTPUT_TOKENS` with zero stale hard-coded `600` or `170` literals remaining in the module.
- Does not start a paid run on merge; worst-case cost reservation (`worst_case_usd`, `--cap-usd`, `PendingRequests`) automatically scales up with `MAX_OUTPUT_TOKENS`.
- Truncation handling remains safe: `call_tagger` catches `ClaudeTruncatedError`, logs usage via `record_llm_call`, and does not retry truncations.
- Clean comparison to sibling Haiku 5.5 modules (`openpublica_question_side.py`: `MAX_OUTPUT_TOKENS = 1_200`; `topic_screen.py`: `MAX_OUTPUT_TOKENS = 3_000`).

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **`web_docs/docs/development/side-reasons.md:99,107` and `packages/llm/src/llm/claude/side_reasons.py:32`:** Operator cost guidance is now out of date relative to the new constants. Using `packages/llm/src/llm/usage/prices.yaml` (`claude-haiku-5-5` interactive: `$0.10/1M` input, `$0.50/1M` output, `$0.125/1M` cache write), the 687-side / 1,628,238-prompt-token baseline documented on line 106 moves from `$0.221` expected / `$0.738` worst case (at 170 / 600, matching the Dec 14 snapshot) to `$0.352` expected / `$1.425` worst case (at 550 / 1600, before any cache-write premium; `RETRIES = 1`). For 527 calls at ~2,370 prompt tokens, expected is ~`$0.270` and worst case (no cache write) is ~`$1.093` (`+$0.00050` per call attempt / `+$0.00100` per side worst case). The Dec 14 numbers are explicitly dated, so keeping them as historical record is fine, but `--cap-usd 0.80` (`side-reasons.md:99`), `--cap-usd 1.00` (`side_reasons.py:32`), and `"The expected cost now assumes 170 output tokens per side"` (`side-reasons.md:107`) will mislead an operator into hitting exit code 2 mid-run. Verified by reading both files and recomputing against `packages/llm/src/llm/usage/prices.yaml`. Fix: update line 107 (or add a short note citing #5974 and `550` / `1600`) and bump the example `--cap-usd` values (or note to run `--dry-run` first).

### 🔵 Nits / suggestions (Minor)
- **`packages/llm/src/llm/claude/tests/test_side_reasons.py:520-522`:** `test_max_output_tokens_leaves_room_for_haiku_thinking` fails against the old `600` value as required for a regression test, though it only asserts `sr.MAX_OUTPUT_TOKENS >= 1200`. Verified by reading `test_side_reasons.py`. Suggestion (no new issue needed): optionally also assert `sr.MAX_OUTPUT_TOKENS >= sr.TYPICAL_OUTPUT_TOKENS` (and `sr.TYPICAL_OUTPUT_TOKENS > 170`) or wire a `call_tagger` unit test verifying `max_tokens=sr.MAX_OUTPUT_TOKENS` is forwarded when `side_reasons.py` is next touched.
- **Commit `86076375aa9e3d91357f72b192871e4d112d670f`:** No `Co-Authored-By:` trailer is present. Verified via `git show --format=fuller HEAD`. Fine if committed directly by the owner; include the trailer if an agent authored the commit.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/5974-side-reasons-max-tokens` matches `<type>/<issue>-<slug>`. PR body has `Closes #5974` and Attributes table (`READ`, `READ-3.1`, `SCRUM-3476`). Issue #5974 has `Story: READ-3.1`, all four sections (`Problem`, `Done when`, `Contract`, `Read first`), `bug` label, claim comment, and Jira sync markers. `PR conventions (linked issue)` passed. |
| Conventional Commits | Pass | `fix(llm): raise side_reasons MAX_OUTPUT_TOKENS to 1600 for Haiku 5.5 thinking (#5974)` (see Nit on co-author trailer if agent-authored). |
| No fabricated data | Pass | Scan clean. |
| New Python in `packages/` | Pass | Only modifies `packages/llm/src/llm/claude/side_reasons.py` and its test; nothing in `scripts/`. |
| dbt for transformations | N/A | No SQL/dbt changes. |
| Naming | N/A | No schema/model changes. |
| Keys | N/A | No `public` model changes. |
| Calendar years | N/A | No date/year fields touched. |
| Scope label matches filter | N/A | No UI/API filter changes. |
| Match evidence on filtered tiles | N/A | No UI/tile changes. |
| Docs | Pass with Should-fix | `web_docs/docs/development/side-reasons.md:99,107` still notes `170` output tokens and `--cap-usd 0.80` (dated Dec 14 snapshot; see Should fix). No new root `.md` files. |
| Telemetry and logging | Pass | Existing `loguru` logging and `record_llm_call` usage tracking unchanged. |
| Tests | Pass | Regression test `test_max_output_tokens_leaves_room_for_haiku_thinking` fails at `MAX_OUTPUT_TOKENS = 600` and passes at `1600`. |
| Shared libraries | Pass | Tested `test_side_reasons.py` and dependent `packages/llm` tests (`test_eval_suite_5606.py`, `test_meeting_digest_3556.py`) against the worktree source. |

## Test Coverage
- **Changed behavior tested:** `sr.MAX_OUTPUT_TOKENS >= 1200` (fails on `600`, passes on `1600`).
- **Not directly asserted:** `TYPICAL_OUTPUT_TOKENS` value and `call_tagger` forwarding `max_tokens=MAX_OUTPUT_TOKENS` (already covered indirectly by constant reference; noted as a Nit).
- **Commands run locally (read-only, worktree source verified via `PYTHONPATH`):**
  - `PYTHONPATH=/home/developer/projects/on-jan1-reasons/packages/llm/src /home/developer/projects/open-navigator/.venv/bin/python -c 'import llm.claude.side_reasons as sr; print(sr.__file__, sr.MAX_OUTPUT_TOKENS, sr.TYPICAL_OUTPUT_TOKENS)'` → `/home/developer/projects/on-jan1-reasons/packages/llm/src/llm/claude/side_reasons.py 1600 550`
  - `PYTHONPATH=/home/developer/projects/on-jan1-reasons/packages/llm/src flock /tmp/open-navigator-tests.lock nice -n 10 /home/developer/projects/open-navigator/.venv/bin/pytest -q /home/developer/projects/on-jan1-reasons/packages/llm/src/llm/claude/tests/test_side_reasons.py` → `23 passed, 1 warning in 0.52s`
  - `PYTHONPATH=/home/developer/projects/on-jan1-reasons/packages/llm/src flock /tmp/open-navigator-tests.lock nice -n 10 /home/developer/projects/open-navigator/.venv/bin/pytest -q /home/developer/projects/on-jan1-reasons/packages/llm/tests/test_eval_suite_5606.py` → `18 passed, 1 warning in 0.37s`
  - `PYTHONPATH=/home/developer/projects/on-jan1-reasons/packages/llm/src flock /tmp/open-navigator-tests.lock nice -n 10 /home/developer/projects/open-navigator/.venv/bin/pytest -q /home/developer/projects/on-jan1-reasons/packages/llm/tests/test_meeting_digest_3556.py` → `35 passed, 1 warning in 0.78s`
  - `/home/developer/projects/open-navigator/.venv/bin/ruff check /home/developer/projects/on-jan1-reasons/packages/llm/src/llm/claude/side_reasons.py /home/developer/projects/on-jan1-reasons/packages/llm/src/llm/claude/tests/test_side_reasons.py` → `All checks passed!`

## Verdict
**approve-with-nits** — Nothing blocking in `86076375aa9e3d91357f72b192871e4d112d670f`. Before merging, wait for the pending required GitHub checks (`Backend Tests (Python)`, `API Types (OpenAPI -> TypeScript)`) on the latest PR head (`be328423d12a00313ec9b5051025150aa736e727`, or newer if the doc/docstring nit is addressed) to complete green. Note for the next paid `side_reasons` run: per `AGENTS.md` (#3974), re-run `--dry-run` and `python3 -m llm.usage.report --month` with the owner before starting, because worst-case reservations are now roughly `$0.00207`/side (no cache write, ~2,370 prompt tokens, 1 retry) — up from `$0.00107`/side.
