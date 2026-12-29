---
pr: 5372
title: "fix(llm): guard run-together agenda labels, timestamps, and headlines (#5351)"
branch: fix/5351-agenda-label-and-timestamp-guards
base: main
head_sha: 4b8441c8e
verdict: approve-with-nits
blocking: 0
should_fix: 1
nits: 5
---

# PR #5372 review: guard run-together agenda labels, timestamps, and headlines

Range: `origin/main...4b8441c8e`, one commit, 4 files (+169/−2). The commit is Conventional (`fix(llm): … (#5351)`). It touches only `packages/llm`, `prompts/` and one new test file. Nothing is added to `scripts/`.

## What I could and could not check

- **Read in full:** the diff, `part1_schema.py` (the models and `validate_part1`), the callers of `extract_agenda_labels_from_text`, and `test_lite_prompt_media_anchor.py`, the existing test that reads the same prompt.
- **Not run:** the sandbox refused my local `python3` and `pytest` calls, so the new tests and the edge-case probes below were traced by reading the code, not executed. Nothing here is "verified by run".
- **Not checked:** CI on `HEAD_SHA`, the PR description (`Closes #5351`) and whether issue #5351 has its four parts. Check the `PR conventions` and `Backend Tests` checks before merging.

## Scans

| Scan | Result |
|---|---|
| Secrets | None. |
| Fabricated data in a served path | None. The `1820`/`3020`, `Atlanta`-style ordinance codes and the Finance/Executive Committee names appear only in tests and as prompt examples. |
| Personal data / privacy | None. No new fields. The prompt change adds no request for traits or identities. |
| Nonprofit and neutral | The new prompt line says "one ordinance held and a separate task-force resolution approved". It is neutral and uses plain verbs (held, approved) with no loaded words. It adds nothing about a position. No new page, so the `NEUTRAL_LINE` rule does not apply. |
| Destructive or bulky data | None. |
| Content safety | No new ingestion path or surface. Not applicable. |

## Findings

### 🟡 Should fix

1. **The headline/outcome fix is guarded only by a prompt string, and one test is circular.**
   - `test_held_and_approved_items_on_same_subject_keep_distinct_headlines` feeds two already-correct decisions through `validate_part1` and checks that they come out correct. It would pass with or without this PR, because nothing in the code merges neighbouring items.
   - `test_lite_prompt_has_total_seconds_and_item_headline_rules` asserts that the literals `"1820"`, `"3020"`, `"total seconds"` and `"own item"` or `"that specific item"` appear in the prompt. That pins the wording, not the behaviour.
   - Part of the fix (the headline rule) cannot be tested without a model call. So either say plainly in the PR that it is a prompt-only change with a wording pin, or drop the circular test and keep the wording pin. As written, the test name suggests coverage that is not there.

### 🔵 Nits

1. **`_RUN_TOGETHER_ORD_RE` has an ambiguity the tests don't cover.**
   - The pattern is `item\s+(?:number\s+)?(\d{1,2})(\d{2})-([0OoRr])-(\d{3,5})\b`. By reading the code, it splits the digits as 1–2 item digits plus a 2-digit year, with the regex's greedy `{1,2}` choosing first.
   - Item `226-0-1688` therefore becomes item `2` plus `26-O-1688`, which is the case the PR wants.
   - A legitimate 3-digit item number run into a code (item `101` + `26-O-1688` = `10126-O-1688`) has five digits and does not match this regex. `_AGENDA_ITEM_RE` then emits the bogus label `10126`. The `_ORD_CODE_RE` `\b` also fails after the digit, so the ordinance label is lost.
   - A plain `item 100-O-1688` would be read as item `1` plus `00-O-1688`. The year `00` is not a real year here, but the regex does not check it. Real captions of this form are rare. Add a test that pins the intended behaviour for these inputs, even if it is "no split".
2. **`_ORD_CODE_RE` runs on any text.**
   - It matches `\b\d{2}-[0OoRr]-\d{3,5}\b` anywhere, and it is not tied to the word "ordinance". It also runs over model-written headlines and summaries in `ingest_agenda_legislation` (`_labels_for_row`), not only captions.
   - A digit-zero-digit string such as `12-0-345` (a phone fragment or a score) would become the label `12-O-345`. It is only a lookup key, so the harm is a missed or spurious label, not wrong data on the site.
   - Only the Atlanta-style `YY-O-NNNN` / `YY-R-NNNN` shape is recognised. Other cities' formats (`2026-O-123`, `O-2026-14`, `Ord. 24-1234`) get no new handling. That is fine for this bug, but the docstring and tests should say the pattern is deliberately narrow.
3. **Duplicate labels.** When the text says "ordinance 26-O-1688", `_ORD_CODE_RE` adds `26-O-1688` and `_ORDINANCE_RE` then adds the same string again. Callers appear to tolerate duplicates, but I did not confirm that. A dedupe that keeps order would be harmless.
4. **`_parse_anchor_seconds` has a few leftover holes.**
   - Clock strings with a negative sign (`"-5:00"`) fail the clock regex and then fail `float()`, so they are returned unchanged. Plain `"-5"` is rejected correctly. `nan` and `inf` strings are also accepted.
   - Plain digit strings such as `"1820"` are not converted and stay as strings, as before. `Number` already allows strings, so this is consistent.
   - `PublicComment.timestamp_start_seconds` and `timestamp_end_seconds` get no validator. The prompt rule is written for `media_anchor` only, so a clock string there still passes unchanged. Say that this is intended, or apply the same validator.
5. **`ValidationResult.data` is mutated in place.**
   - `validate_part1` rewrites `raw_anchor[field_name]` inside the caller's `data` dict, but the `ValidationResult` docstring still says `data` is "the parsed dict, as the model wrote it". The docstring is now slightly wrong, and a caller that keeps the original dict sees it change.
   - This is probably intended (`ok=True, data=data` was already the same object). Update the docstring, or copy the dict.
   - The sync is safe against a length mismatch. `zip(..., strict=True)` cannot raise there, because pydantic's `_null_list` turns a `null` into `[]` and the non-list case is skipped before the zip. The `":" in raw_val` test matches exactly the strings the validator converts.
   - Coverage gap: the sync loop also handles `uncontested_items`, but no test covers it.

## Test coverage

| Area | Guarded? |
|---|---|
| `226-0-1688` splits into `2` and `26-O-1688` | Yes, with a spaced variant and `26-R-4467`. |
| Clock → seconds (`30:20` → 1820, `01:02:03` → 3723) | Yes. |
| Negative number rejected | Yes, for an int. Not for negative strings or clock strings. |
| 3-digit item numbers, non-Atlanta codes | No (nit 1, nit 2). |
| `uncontested_items` sync | No (nit 5). |
| Headline/outcome fix | Wording pin only (should-fix 1). |

The new prompt line sits right next to the `media_anchor` rule that `test_lite_prompt_media_anchor.py` pins (`"Never estimate or invent a time"`). That sentence is still in the line, so that test should still pass. I did not run it.

## Compliance table

| Rule | Status |
|---|---|
| Issue first and branch name | Branch is `fix/5351-agenda-label-and-timestamp-guards`. The PR body and issue were not checked. |
| Conventional Commits | Yes. |
| New Python in `packages/` | Yes. |
| No fabricated data | Yes. |
| Docs with the change | A prompt and validator change with no governed page. Fine if the issue's "Done when" does not name one. |
| Logging | No new logging. |

## Verdict

**approve-with-nits.** I found nothing blocking. The label split and the timestamp parsing are correct for the case in the issue. They are tested for that case, but not for the edge cases above, and I did not run the tests. Please deal with should-fix 1 (the circular test) or state in the PR that it is a wording pin, and confirm CI is green before the squash-merge.
