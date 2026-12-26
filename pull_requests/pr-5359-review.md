---
pr: 5359
branch: fix/5350-lite-prompt-competing-views
title: "fix(llm): ask for competing_views in policy_analysis_lite prompt (#5350)"
author: unknown (`gh` is not installed here, so the PR author could not be read)
reviewed_at: 2026-12-25
reviewer: coordinator (read-only; no subagents)
verdict: approve-with-nits
---

# PR Review: fix(llm): ask for competing_views in policy_analysis_lite prompt (#5350)

## Summary
The lite prompt (`prompts/policy_analysis_lite.md`) never asked for `competing_views`, so lite-pass decisions reached `event_decision` with a null `competing_views`. `area_concern` and `decision_people` read that column. The PR adds a "Competing views" section and the matching block in the JSON schema, plus a test file. The change is prompt-only, with no code or dbt change, and it fits the downstream consumers I traced. The wording is neutral. Two things hold it back from a plain approve. The `held_by` slug instruction is looser than the full prompt's, and the tests check the prompt text plus a hand-built payload, not anything a model produced. Neither blocks the merge. I could not read CI or run the test locally, so the verdict assumes the required checks are green.

## Scope of Change
- Files changed: 2 (+103 / -0)
  - `prompts/policy_analysis_lite.md` (+28)
  - `packages/llm/tests/test_lite_prompt_competing_views_5350.py` (+75, new)
- Areas touched: packages (llm prompt and test)
- Commits: `10bba2c3b fix(llm): ask for competing_views in policy_analysis_lite prompt (#5350)`
- Range reviewed: `origin/main...HEAD` (merge base to `10bba2c3b`)

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | Not checked: `gh` is not installed in this session |
| `pytest packages/llm/tests/test_lite_prompt_competing_views_5350.py` | Not run: the sandbox required approval for the command, so I read it instead |
| `ruff check` on the new test | Not run |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. The names, vote tally and "Oak Street" example are inside a test and inside prompt examples. They are not in a served path.
- **Personal data and privacy:** clean, with one thing to watch (see Nit 2). The prompt asks for `firstname_lastname_role` slugs of named speakers. This matches the existing lite `speaker_id` rule and the full prompt. Serving shortens private residents to "First L." in `decision_people.person_for`, and school-board meetings show no residents at all. The prompt adds no sensitive traits and no minors.
- **Nonprofit and neutral:**
  - The new text tells the model to "use plain, measured words attributed to the speakers; do not take a side." The labels are descriptive ("Housing supply", "Resident opposition", "Neighborhood parking").
  - It uses no loaded verbs and gives no verdict for a place.
  - It captures opposition even when the vote was unanimous, which gives a fuller record and does not lean either way.
  - The change adds no page or UI text, so the "For information and research only" line does not apply.
- **Destructive or bulky data changes:** clean.

## Strengths
- It fixes the cause. The full prompt already defines `competing_views`, but the cheap pass never asked for it. The PR reuses the full prompt's key names (`dominant_view`, `counter_views[]`, `view_label`, `problem_diagnosis`, `causal_story`, `proposed_remedy`, `held_by`).
- The "unanimous is not proof of no objection" rule is the right guard. `area_concern.sql` counts only `counter_views` objections, so models that leave the array empty whenever the vote was unanimous would under-report concerns.
- Output stays small: one sentence per field, and `held_by` may be `[]`. The prompt never asks the model to invent a name.

## Downstream compatibility
| Consumer | Result |
|---|---|
| `packages/llm/src/llm/gemini/part1_schema.py` | Compatible. `Decision.competing_views` is `Optional[dict[str, Any]]`, so any shape validates. The new schema block cannot fail validation. The same looseness means a malformed `competing_views` is accepted silently (see Should fix 1). |
| `dbt_project/models/bronze/bronze_decisions_from_ai.sql:75` | Compatible. It takes `decision_data->'competing_views'` as jsonb with no shape assumption. |
| `dbt_project/models/marts/area_concern.sql:29,42` | Compatible. It requires `jsonb_typeof(counter_views) = 'array'` and reads `view_label`, `problem_diagnosis`, `causal_story` and `proposed_remedy` from each object. Those are the keys the lite prompt now asks for. A null or missing value is filtered out. After a re-run, lite decisions will add rows to this mart (see Should fix 2). |
| `api/routes/decision_people.py` | Compatible, with a caveat. `_slugs()` takes any list of strings, and `parse_slug` accepts `firstname_lastname_role` when a role phrase is present or the slug is a plain "first last" (see Should fix 1). |

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **`prompts/policy_analysis_lite.md:58`: the `held_by` identifier rule differs from the full prompt.**
   - The full prompt (`policy_analysis_part_1.md:181-185`) says `held_by` holds `people[].person_id` values. Every id must resolve to a `people[]` entry, and council members are identified by the movers, seconders and voters.
   - The lite prompt says `firstname_lastname_role` slugs, reused from `public_participation[].speaker_id`. It never mentions `people[]`, the mover, the seconder or the dissenting voters.
   - Members of the body (the "jane_smith_council_member" in the test) are therefore not tied to any defined identifier in lite. A slug like `jane_smith` with no role word is parsed only when the speaker name is two plain tokens, and anything else is dropped.
   - The failure is quiet: the "Who held this view" panel and `decision_people` would show fewer named people for lite rows than for full rows.
   - Fix: tell the model to reuse the same slug it gives each person in `people[]` or `public_participation[].speaker_id`. Or state in the prompt that officials use the `firstname_lastname_<title>` form, as in the example.
   - I verified this by reading both prompts and `parse_slug`. I did not run a model.
2. **Cost and coverage: the PR does not say how much the lite pass grows.** The new block adds one nested object per decision, so output tokens go up. The lite pass is the cheap one, and the owner's rules ask for a measure before any big run (AGENTS.md, "Big jobs"). The PR makes no re-run and no spend, so this is not blocking. A short note on the expected token growth, and on whether existing lite rows will be re-run to backfill, would help. Without a re-run, only newly analyzed meetings gain `competing_views`. Any per-place counts that mix old and new lite rows would shift between meetings analyzed before and after this change. The "Trends are shares" rule applies to anything that compares them.

### 🔵 Nits / suggestions (Minor)
1. **`packages/llm/tests/test_lite_prompt_competing_views_5350.py`: the tests guard the text, not the behaviour.**
   - Test 1 and test 2 fail if someone deletes the section or the schema keys, which is the regression this PR is about. That is a real guard.
   - Test 3 only proves that `validate_part1` accepts a hand-built payload. `competing_views` is a plain `dict`, so the same test would pass before this PR and would pass for any dict. It does not show that the lite prompt yields this shape.
   - The slicing (`LITE.index("## Rules")`, `'"public_participation": [\n'`) breaks on a harmless heading or whitespace change. The `unanimous` check is a substring match.
   - Fix: say in the docstring that test 3 only documents the shape. Optionally add a test that the schema example parses as JSON once the string placeholders are filled in.
2. **Prompt example slug.** The test uses `david_craig_resident`, copied from the prompt's own example. Both are fictional, so no privacy issue. The Privacy rules still apply to the served names ("First L.").
3. **`prompts/policy_analysis_lite.md:49-60`: the schema block says the dominant view is for "the prevailing side".** The prose says "both sides of each debated or opposed item". For a routine item with one view, nothing says whether to emit a `dominant_view` with empty strings or `null`. A one-line rule ("`null` for routine items") would keep the output consistent.
4. **Docs.** The change alters what the lite pass emits. A line in `web_docs/docs/development/transcript-analysis-cost.md` (it already mentions `competing_views`) would meet the "Docs with the change" rule. Not required for a prompt-only fix, and the PR body (which I could not read) may already name a page.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Likely | Branch is `fix/5350-lite-prompt-competing-views`. The commit names #5350. I could not read the issue or the PR body, so `Closes #5350` and the four issue parts are unchecked. |
| Conventional Commits | Pass | `fix(llm): …`. The co-author trailer was not visible in my log output. |
| No fabricated data | Pass | Only test and prompt examples. |
| New Python in `packages/` | Pass | The new test is in `packages/llm/tests`. Nothing is added to `scripts/`. |
| dbt for transformations | Pass | No SQL or Python transformation change. |
| Privacy and data ethics | Pass | No sensitive traits or minors are asked for. Names stay in the source and are shortened at serving. |
| Nonprofit and neutral | Pass | "Do not take a side", measured wording, speaker attribution. |
| Docs | Nit | See Nit 4. |
| Tests | Partial | See Test Coverage. |
| Shared libraries | Not verified | Dependents (`api/routes/decision_people.py`, the dbt models) were read, not run. Their tests would be unaffected by a prompt edit, but I did not run them. |

## Test Coverage
- **Covered:** the "Competing views" section is present with every key and the unanimous rule. The JSON schema block carries the keys. `validate_part1` keeps the field on a decision.
- **Not covered:**
  - Nothing tests model output against the prompt. That would need a recorded model answer for a lite run, kept as a fixture. A no-network recorded-output test would be the strongest guard.
  - Nothing tests that the lite output flows through `bronze_decisions_from_ai` and `area_concern` (dbt needs the warehouse).
- **Run locally:** nothing. The pytest command needed approval that was not available, and `gh` is not installed, so CI was not read. The first two tests should pass, since the prompt and test come from the same commit, but that is a reading and not a run.

## Verdict
**approve-with-nits.** The change is small and neutral, and it is compatible with `part1_schema.py`, `bronze_decisions_from_ai.sql`, `area_concern.sql` and `decision_people.py`. Before merging, confirm the required CI checks are green on `10bba2c3b`, because I could not read them. The held_by wording (Should fix 1) is worth fixing in this PR or filing as an `action-item`. Say in the PR whether existing lite rows will be re-run (Should fix 2).
