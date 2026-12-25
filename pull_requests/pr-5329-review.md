---
pr: 5329
issue: 5272
branch: fix/5272-withhold-private-shelter-locations
title: "fix(shelters): propagate location_withheld and broaden DV patterns"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: claude-cli (cross-model review)
verdict: approve-with-nits
---

# PR #5329 review: withhold private shelter locations (Refs #5272)

## Summary

The change touches two files.

- **`dbt_project/models/marts/homeless_resource.sql`** now has three parts:
  - A broader private-shelter pattern: domestic violence/abuse, intimate partner violence, family violence, battered women, sexual assault, rape crisis, safe house, DV/abuse shelter, violence crisis/prevention/intervention/shelter/center/services, and women's crisis/safe.
  - A new `withheld_keys` CTE: when any listing is flagged, every other listing with the same normalized name, city and `state_code` also gets `location_withheld = true`.
  - A split of the old `tags` CTE into `tags_raw`, `withheld_keys` and `tags`.
- **`tests/test_homeless_resource_privacy_5272.py`** is new. It uses synthetic names only.

The change is fail-closed. It can only withhold more locations, never fewer.

I did not query any real shelter rows. This review is based on the diff and the model source only.

## Rubric

| Check | Result |
|---|---|
| Secrets | None in the diff. |
| Fabricated data | None. The tests use "Example …" strings that never reach a served path. |
| Personal data / privacy | Improves privacy. The diff adds no addresses, names or coordinates. Tests use synthetic names. |
| Nonprofit / neutral | Not applicable. |
| Destructive or bulky changes | None. It is a dbt mart edit plus one test, with no deletes and no data files. |
| Issue first / branch name | Branch `fix/5272-withhold-private-shelter-locations` follows the convention. I could not read the PR description (the GitHub MCP is down), so confirm it says `Refs #5272`. |
| Conventional Commits | Pass. The single commit is `fix(shelters): …`. |
| dbt for transformations | Pass. The logic is in the dbt model. |
| Naming | `state_code` is kept. No `dim_` or `fact_` names. |
| Keys | The change adds no columns and the model's grain is unchanged. `location_withheld` was already declared in `_schema_homeless_resource.yml`. |
| Docs with the change | The model header comment is updated. The `location_withheld` description in `_schema_homeless_resource.yml` still says "(domestic violence)" and is now narrower than the behavior (see Findings, nit 3). |

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

1. **The propagation test only greps the SQL text.**
   - `test_location_withheld_propagates_across_normalized_name_city_state` asserts that strings such as `"wk.name_key = tr.name_key"` appear in the file.
   - It never checks behavior. A refactor that breaks the join semantics would still pass.
   - Add a small dbt unit test, or a seed-based singular test with synthetic rows, asserting two things: a sibling row with the same name, city and state has a null address, latitude and longitude, and a row with a different name or city is untouched.
   - This matters because the whole point of the PR is that propagation works.

2. **Curly apostrophes are not matched.**
   - The pattern uses `women''?s` (ASCII `'` only).
   - Scraped or LLM-sourced text often uses `’`, so "Women’s Crisis Center" would not match.
   - Use `women[''’]?s`, or normalize quotes in `txt` before matching. The test has no case for this.

### 🔵 Nits

1. **Propagation key is exact-match only.**
   - `name_key` only lowercases and collapses punctuation.
   - Variants such as "The X Shelter" versus "X Shelter", "Inc" suffixes, or differing city spellings will not propagate.
   - Rows with a null `state_code`, or an empty city or name, are deliberately skipped, which is correct for avoiding false merges.
   - This is a known residual gap, not a defect. Consider mentioning it in the PR body or the issue.
2. **Over-withholding from description matching.**
   - `txt` is name plus description.
   - A general shelter whose description lists "domestic violence" or "sexual assault" among its services will lose its address and pin, and so will same-name siblings.
   - This is the safe direction and matches pre-existing behavior for "domestic violence". Terms like "sexual assault" and "family violence" widen it. A one-line note in the docs would help.
3. **`_schema_homeless_resource.yml` descriptions are now narrower than the behavior.** The `address`, `latitude` and `longitude` descriptions say "location_withheld (domestic violence)". Update them to "private shelter (see model header)".
4. **`geom_pt` still uses the source's own latitude and longitude for a withheld row.**
   - The first `case` branch ignores `location_withheld`.
   - This does not leak. `geom_pt` is only used internally for the county and place joins and the `placed_by` flag, and the emitted `latitude` and `longitude` are nulled.
   - The place and county geoid is therefore derived from the true point, which is acceptable at that granularity.
   - Worth a comment so a future change does not expose `geom_pt`.
5. **The regex test approximates PG with Python.** It maps `\m` and `\M` to `\b` and `''` to `'`. That is adequate for the simple alternation here, but it is not a Postgres test. Item 1 under Should fix addresses the gap.

### Specific checks requested

- **Grain / fan-out: preserved.**
  - `withheld_keys` is `select distinct state_code, city_key, name_key`.
  - The `left join` in `tags` is on exactly those three columns, so the right side is unique per key and cannot multiply rows.
  - Row count and `resource_id` grain are unchanged.
  - A null `state_code` never matches in the join (and is also filtered out of the keys). That is fail-open for that edge, noted under nit 1.
- **Postgres regex validity: valid.**
  - The single quote is correctly doubled (`women''?s`) inside the SQL string literal.
  - `\m(...)\M` wraps the whole alternation, so word anchors apply to every alternative.
  - `safe ?house`, `[^a-z0-9]+` and `'g'` are valid ARE syntax.
  - The file already relies on `\m` and `\M` elsewhere, so `standard_conforming_strings` assumptions are unchanged.
  - Because of the trailing `\M`, "violence centre" is matched, but "violence centers" is not. The `center|centre` alternatives are followed by `\M`, so a plural like "Family Violence Centers" is missed unless "family violence" matches first (it does in that case). Consider `\M` removal or an `s?` for the `violence (…)` alternatives.
- **Real PII exposed: none.** The diff and tests contain no real names, addresses or coordinates. Output `address`, `where_inside`, `latitude` and `longitude` are all null when `location_withheld`. `geom_pt` is internal only. `phone`, city and ZIP stay visible, which is the documented intent.
- **Secrets, fabricated or destructive: none.**

## Tests

- **What is covered:** the Python parametrized test extracts the regex from the SQL and checks 14 synthetic strings, 11 positive and 3 negative. The 3 negatives include "Family Emergency Shelter" and "Homeless Day Shelter", which do not match.
- **What is not covered:** curly apostrophes, plural endings and `\m`/`\M` behavior under real Postgres.
- **Not run:** I did not run the tests or `dbt` here, per the repo rule against whole-suite runs. Before merge, run `flock /tmp/open-navigator-tests.lock nice -n 10 pytest tests/test_homeless_resource_privacy_5272.py`, and `dbt ls --select homeless_resource+` to confirm the downstream consumers. I did not check CI.

## Verdict

**approve-with-nits.** The change is safe, preserves grain, uses a valid Postgres regex, and exposes nothing new. Before or soon after merge, add a behavior-level propagation test (Should fix 1) and handle curly apostrophes (Should fix 2).

## Follow-up applied
- Added curly apostrophe support (`women[''’]?s`) and plural endings (`shelters?`, `centers?`, `centres?`, `safe ?houses?`).
- Added synthetic regression test cases for curly apostrophe and plural `Violence Centers`.
