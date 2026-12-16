---
pr: 3946
branch: test/446-golden-scorer
title: "test(llm): score an analysis run against hand-checked golden meetings"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 8)
verdict: approve
---

# PR Review: test(llm): score an analysis run against hand-checked golden meetings

## Summary

Adds `python -m llm.eval.score_golden`, a read-only scorer that compares a folder of Part 1 analyses with hand-checked golden meetings. It reports decision recall, quote verbatim-match rate, amount accuracy, speaker recall, schema conformity and the run's prompt version. The golden folder ships empty, and a test makes sure that only files naming a checker, a date and a source can be added, so no synthetic example can pose as a checked meeting. Verdict: approve. It is a library module with tests and a doc, it calls no model, and it touches no served path.

## Scope of Change

- Files changed: 6 (+~520 / -0)
- Areas touched: packages (llm), web_docs
- Commits: test(llm): score an analysis run against hand-checked golden meetings (#446)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at time of writing (no frontend change) |
| Documentation Build | pending (adds `development/golden-meetings.md`) |
| Backend Tests | pending (local: the new tests pass; ruff clean) |
| API Types | pending (no API change) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. No served path. The synthetic meetings live only in the test's tmp_path.
- Personal data: clean. The doc says residents are `First L.` in golden files.
- Privacy and data ethics: clean.
- Destructive or bulky data changes: none.

## Strengths

- A new entry point is a package CLI (`python -m llm.eval.score_golden`), as `CLAUDE.md` asks.
- Reuses `llm.prompt_version.prompt_version_from_meta` rather than a second version scheme.
- Missing and unparseable analyses score zero and are listed, so a broken run can't look better by leaving meetings out.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- Decision matching is keyword-based. Pick `match` words carefully, as the doc says: words too common in headlines would inflate recall.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `test/446-golden-scorer`, `Refs #446` |
| Conventional Commits | Yes | |
| No fabricated data | Yes | Golden folder empty; guard test |
| New Python in `packages/` | Yes | `packages/llm/src/llm/eval/` |
| Docs | Yes | `development/golden-meetings.md` |
| Telemetry and logging | Yes | loguru for errors |
| Tests | Yes | 10 |
| Shared libraries | Yes | New module only; nothing else imports it |

## Test Coverage

Each score, the edge cases and the CLI are covered. Not covered: real analyses, which wait for the golden meetings.

## Verdict

approve. Merge when the required checks are green.
