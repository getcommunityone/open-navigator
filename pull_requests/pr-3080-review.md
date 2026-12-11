---
pr: 3080
branch: feat/3042-gemini-audio-extract
title: "feat(llm): two-pass meeting reading, Gemini transcript then Claude analysis with code checks"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (read-only pass over the range, each finding traced in the code)
verdict: approve-with-nits
---

# PR Review: feat(llm): two-pass meeting reading, Gemini transcript then Claude analysis with code checks

## Summary
Adds the Gemini audio transcript pass (`llm.gemini.audio_extract`), the Claude Pass 2 analysis with code checks
(`llm.claude.meeting_pass2`), a static review page (`llm.gemini.pass2_review`), model prices and a doc update. It is
library code in `packages/llm` with CLI entry points; nothing is served and merging starts no paid run. The quote,
speaker and summary checks work as documented and are tested. Nothing is blocking. The cost cap is enforced against
real spend for Claude but only against an estimate for Gemini, the Gemini price ignores the audio rate, and the review
page can show a private resident's self-introduced name inside a quote. Those are worth fixing before the next paid
batch, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 10 (+3064 / -9, no generated files)
- Areas touched: packages (llm), dbt_project (seed), web_docs
- Commits:
  - 4f25ee22b feat(llm): Gemini audio pass smoke and sliced transcript
  - 0e2d563e2 feat(llm): slice-relative turn times, caption snapping and compare
  - b6a33175c feat(llm): Pass 2 meeting analysis on Claude Haiku 5.5, with code checks and one Sonnet re-run
  - 1b20c94f5 fix(llm): read each slice's times as clip or video time
  - f3d563461 feat(llm): batch runner with retries and slice reuse, and a review page
  - 7f93cfeb8 fix(llm): Pass 2 quote check reads speaker numbers ... and the cap counts real spend
  - 5bbf1d1e9 Merge origin/main
  - c62001a9d docs(development): the Gemini pass code section says what was built
- Range reviewed: `origin/main...c62001a9d`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types | queued at review time (head c62001a9d) |
| PR conventions | in progress at review time |
| CodeQL | queued / in progress |
| Local `pytest` llm package (claude, gemini, tests) | 924 passed (run by the author, not re-run here) |
| Local `ruff check` | clean (author) |
| `dbt ls` | not run: the change is a seed row only, no model |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. A pattern grep over the diff (Gemini/Anthropic key shapes, passwords, tokens) found nothing; keys are read from the environment by name.
- Fabricated data in a served path: clean. No `api/` or `web_app/` change. Prices carry a source and read date; the review page reads real report files and shows nothing when there are none.
- Personal data: clean for what is served (nothing is). See finding 3 for the review page.
- Privacy and data ethics: the scraper reads a public YouTube URL through the Gemini API, not a site. Flags for minors, students and individual cases are requested in the prompt and honoured when the page is built. No sensitive-trait inference is asked for. See finding 3.
- Destructive or bulky data changes: clean. Writes go under `data/cache/gemini_audio/`; nothing is deleted; no large file is committed.

## Strengths
- Replies are written to disk before anything that can fail, and `spent_on_disk` counts each paid Gemini interaction once, so a rerun does not double count or lose spend.
- `run_analyze` computes the worst case (exact prompt tokens from `count_tokens`, `MAX_OUTPUT_TOKENS` for both Haiku and the Sonnet re-run) and refuses to send over the cap; the batch hands Claude `cap - spent_on_disk`.
- The quote check is code, whole-word and in order (`quote_in_turn`), pinned to the cited turn or the same speaker's neighbour turn; unit tests cover "acceptable" vs "unacceptable".
- Flagged speakers' sides are kept in bronze with `flagged` and dropped from the page; speaker names are not rendered.
- Tests cover the checks, the CLI paths and slice time handling.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **Gemini spend is capped on an estimate, not on real spend, while a transcribe runs.**
   `packages/llm/src/llm/gemini/audio_extract.py:763-772` compares only the up-front estimate (29 tokens/s video in,
   40,000 output tokens per hour) with `--cap-usd`, then sends every slice with `max_output_tokens` 65,536 and no
   running total. Verified by reading the loop (`run_transcribe`): `tot_in`/`tot_out` are summed only after the loop.
   In `run_batch` the per-meeting cap is `gem * 1.5 + 0.01` (line 1027), which is always above `est`, so the check never
   fires. The batch-level guard (`spent + gem + claude > cap`, line 1005) uses the same estimate. A meeting that
   outputs more than the estimate (long slices, thinking tokens) overruns the cap, and the overrun is only seen after
   the money is spent. Fix: stop between slices when `spent_on_disk` plus the next slice's worst case (65,536 output
   tokens) would pass the cap, and pass the real remaining cap into `run_transcribe`.
2. **Gemini cost ignores the audio rate, so spend and the cap are under-counted.**
   `audio_extract.py:55-58`, `:949` and the `cost` lines price every input token at the $0.25 video rate; `prices.yaml`
   says audio input is $0.50 and that "audio-heavy calls are under-priced here". The smoke report names the figure
   `cost_usd_audio_rate`, but it is computed at the video rate. Input is the smaller share, so the error is small, but a
   cap that must never be exceeded should price the worst case (all input at $0.50) or read the per-modality token
   counts from the usage block. Verified by reading the constants and the three cost computations.
3. **The review page can show a private resident's name inside a quote.**
   `pass2_review.py:106` scrubs phone, email and street address only. Public comment quotes of 5-30 words routinely
   include "My name is Jane Doe" or a street name; the model is told to name no member of the public only in the
   summary, not in quotes. The module docstring says the page "shows no speaker names", which is not guaranteed for
   quote text. The page is local and static today (bronze-style review), so this is not blocking, but it carries
   YouTube links and is meant to be shared. Fix before it is shared or served: reduce a self-introduced name to
   "First L." (or drop quotes that match a "my name is" / "I'm <Name>" pattern) and word the docstring accurately.
4. **Pass 2 outcome is not independent of the model's own claim, and docs disagree about it.**
   `meeting_pass2.py:12` says the outcome is derived "tally first, then the stated result", but `derive_outcome`
   (`:319`) lets the stated result win and only records a note when it differs from the count. `needs_escalation`
   (`:421`) looks at summary problems and the dropped-quote share only, never `outcome_notes`, so a "passed" result
   on a 2-5 count passes the checks and is kept. The module docstring also says escalation happens on "any
   contradiction". Decide the rule (the supermajority case is real) and either escalate on a count that disagrees with
   a plain passed/failed result when the vote needs only a majority, or correct the docstring and surface
   `outcome_notes` on the review page. Verified by tracing `check_answer`.
5. **The issue's Done-when is not met by this PR but it says `Closes #3042`.**
   Issue #3042 lists `submit`, `collect`, `load` and the bronze table `bronze_meeting_audio_extract_gemini`, and an
   audio-only `content_layers` call; the PR ships `transcribe/restitch/compare/analyze/recheck/batch` (the module
   states it never sends `content_layers`) and moves loading to #3076. Add a dated line to #3042 recording the change
   (AGENTS.md: never rewrite the original text) or use `Refs #3042`.
6. **The review page labels two topics wrongly.** `pass2_review.py:30,32` maps `water-fluoridation` to "Health care"
   and `local-taxation` to "Jobs and workforce". A fluoridation or tax quote would be shown under the wrong topic
   chip. Give them their own names or leave them unlabelled (`topic_of` returns `None` for unknown slugs).

### 🔵 Nits / suggestions (Minor)
1. `meeting_pass2.py:36` hard-codes `PRICES` that duplicate `llm/usage/prices.yaml` and the dbt seed; three places to
   update on a price change. Read from the yaml loader that `llm.usage` already has.
2. `meeting_pass2.py:214` `same_speaker` compares only the speaker number (`S8`), so `s1:S8` and `s2:S8` match. This
   is safe because the stored label is overwritten with the cited turn's own speaker and the quote must be in that
   turn, but the function name and the "same speaker" claim in the PR overstate what it checks. Say so in the
   docstring.
3. `audio_extract.py:55` `PRICES["batch"]` is defined but only `interactive` is ever used; remove or use it.
4. A vote whose `item_id` is not in `items` is silently added to `outcomes` (`derive_outcomes`); harmless, but a
   summary claim about it then passes as "known item".

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Partly | Branch and `Closes #3042` correct; Done-when differs from what ships (finding 5) |
| Conventional Commits | Yes | All commits typed and scoped; co-author trailer present |
| No fabricated data | Yes | Nothing served; no placeholder figures |
| New Python in `packages/` | Yes | `packages/llm`, run with `python -m llm.gemini.audio_extract` etc.; nothing added to `scripts/` |
| dbt for transformations | Yes | Only a price seed row; no SQL logic in Python |
| Naming | n/a | No served models |
| Keys | n/a | Seed rows only; `(model_key, api_mode, rate_window)` pattern kept |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | No frontend |
| Docs | Yes | `topic-sentiment-diarization-plan.md` updated in the same PR |
| Telemetry and logging | Yes | `loguru` throughout; usage rows through `record_llm_call` |
| Tests | Yes | New tests for checks, CLI and slice times; cap-overrun path (finding 1) has no test |
| Shared libraries | Yes | llm package suite run (924 passed); dependents not separately named |

## Test Coverage
Covered: quote matching, speaker numbers, outcome derivation, summary checks, escalation rules, the analyze CLI exit
codes and cap refusal, slice-relative time reading, caption snapping. Not covered: a transcribe that spends more than
its estimate (finding 1), and the review page's scrub on names (finding 3). The author reports 924 passing tests and a
clean `ruff check`; they were not re-run in this review. No paid API was called.

## Fixes after review (2026-12-10)
Fixed in 3e8d9679e, 819f9feac and 43aaca694 (head before this note). The author ran the llm suite (claude/tests,
gemini/tests, packages/llm/tests): 1057 passed. `ruff check` is clean on the changed files. No paid API was called and
no run was started. Three verifiers then re-checked the head at 43aaca694 against the code, using fakes only.

### Should fix
1. **Gemini cap on real spend (fixed, one gap left).** Before each transcribe slice, the slice's worst case (video at
   the audio rate, full output cap) is added to spend on disk, this run's slices and any request that may have been
   billed without a reply. If the total would pass the cap, the run stops cleanly with exit 4, keeping the partial
   transcript and the paid slices. Each request is written to a `-pending.json` reservation before it is sent.
   `spent_on_disk` counts unsettled reservations at their worst case, and also counts `-ended.json` final states and
   poll traces that carry usage. The batch passes its real spend in and gives Claude only what is left. A standalone
   transcribe counts the video's spend on disk. Smoke checks its worst case at `SLICE_OUTPUT_TOKENS_MAX` and sends
   `end_offset`. `max_output_tokens` per 30-minute slice dropped from 65,536 to 32,768; the 199 saved slices wrote at
   most 12,619.
   Claude Pass 2 calls get the same treatment: a pending file at `estimate_usd` before each call, settled when the call
   ends, and cleared only after the report is saved. The messages client has `max_retries=0`. Only a 429 or 5xx refusal
   before any output is retried (2 tries, waits of 10s then 20s), and it is settled at $0. An error event inside a 200
   stream is counted at its worst case. New tests: `test_a_kill_during_sonnet_leaves_haiku_and_the_sonnet_worst_case_on_disk`,
   `test_once_the_report_is_saved_its_cost_is_counted_once`, `test_an_error_event_mid_stream_is_counted_at_its_worst_case`,
   `test_the_paid_call_gets_no_sdk_retries`, `test_a_refused_status_is_retried_free_and_not_counted`.
   **Still open (verifier, confirmed with a fake-only probe):** `PendingRequests.settled()` does not remove the id of
   the request it settles. Take a slice whose POST dropped (`sent`), was retried (`sent`, `started("X")`) and completed.
   `pending_on_disk` subtracts X because its raw reply is saved, so `left = 1 - 1 = 0`, and the dropped request's worst
   case ($0.075 in the probe) disappears from `spent_on_disk`. `run_batch` reads `spent_on_disk` again after every
   meeting, and a rerun starts from it, so each billed dropped POST lets a batch pass `--cap-usd` by about one slice's
   worst case. Fix: track settled ids (or unsettled ids) per request, and add the regression test sent, sent, started,
   saved, settled, where `spent_on_disk` must equal the slice cost plus the worst case. Smaller points:
   `VIDEO_TOKENS_PER_SECOND=29` is a measured margin over the 28.3 observed and only warns when exceeded; standalone
   `run_analyze` ignores `spent_on_disk` for the video; the Sonnet reservation uses Haiku's `count_tokens`.
2. **Audio rate (fixed).** Prices are read only from `prices.yaml` through `gemini_rates()`, which has a new
   `audio_input_usd_per_1m`. The run refuses to start if that rate is missing. In the 60 meetings' saved usage, every
   input token is VIDEO (8,867,290) or TEXT (42,974); no reply has an AUDIO count, because a YouTube URL's frames and
   soundtrack come back as one video count. So VIDEO, and any input the breakdown doesn't cover, is priced at the audio
   rate ($0.50/M, the upper bound), and TEXT at $0.25/M. `spent_on_disk` uses the same `gemini_usage_cost`.
   Re-priced spend from disk for all 60 meetings (87.6 h): Gemini $4.67 at the old rate, $6.89 corrected; Claude $2.14;
   total $6.81 old, $9.03 corrected. That is about $0.079 per video hour for Gemini and $0.103 with Pass 2. The plan
   doc carries the figures.
3. **Private names in review-page quotes (partly fixed, still open).** In quotes from anyone who isn't an official or
   staff, `shorten_names` now reduces names to "First L." in these cases:
   - self-introductions ("my name is", "I'm", "name's", "this is", "go by", "call me", "my last name is");
   - a greeting, a word to the chair or a "Name:" label before the name;
   - "<Name> here", "<Name>, resident of", "<Name> from <Place>";
   - a name next to an address, phone or ZIP, and the title forms;
   - spelled-out names and repeated surnames;
   - names given to a neighbour, spouse or friend (a child's name is removed whole).
   `scrub()` also removes 7-digit phones and "live at <number> <Street>". Name words may be any letters, and ordinary
   capitalised phrases are protected (Holy Spirit, Catholic Charities, Black Lives Matter, Tuscaloosa County,
   "Resolution 2024-123"). There are 27 leak tests and 16 false-positive tests. No kept quote among the 193 saved sides
   changes, and no full private name is left in any saved public quote. The docstring and plan doc are reworded.
   **Still open (verifier):**
   - A full name that opens a quote still leaks when the turn has no heard name, and 31 of the 53 kept public quotes
     have none. Examples: "Jane Doe, I'm against this.", "Jane Doe. I oppose.", "Jane Doe, Tuscaloosa.", "Yes, Jane
     Doe, I've lived here", "Um, Jane Doe, uh,", "John Doe; I live on Oak.", "Jane Doe, my address is ...",
     "It's Jane Doe here from Northport", "Sincerely, Jane Doe", "I'm john doe and I oppose."
   - A one-word heard name is treated as a surname: heard "Jane" turns "Jane Doe" into "J. Doe".
   - The role that decides whether names are cut is the Pass 1 role, so a resident labelled "official" is not cut.
   - Summary and missed-items text are scrubbed for contact details only.
   - "In 1995 Main Street" is read as an address.
   Fix the opening-name and one-word cases with the regression tests above before the page is shared.
4. **Outcome follows the tally (fixed, two gaps left).** In `derive_outcome`, a count decides when one exists. These
   are now problems that escalate to Sonnet once: a passed/failed result the count contradicts, a result outside
   OUTCOMES, a stated `no_vote`, a motion that didn't carry, and a count that isn't a number. `needs_escalation`
   includes `outcome_notes`. A Sonnet answer that still fails is recorded with `passed=False`. The docstrings match the
   code, and the page shows only derived outcomes. Tests: `test_passed_on_a_losing_tally_escalates`,
   `test_passed_on_a_winning_tally_is_fine`, `test_without_a_tally_the_stated_result_is_kept`, the parametrised result
   tests and `test_a_result_against_its_tally_escalates_to_sonnet`.
   **Still open (verifier):** two votes on one item that disagree end with the last one winning and no note. A vote
   that isn't an object, or `votes` given as a dict, is dropped without a note, so the item is served as `no_vote`.
   Add notes for both, and tests for each.
5. **Issue Done-when vs what ships (fixed).** #3042 has a dated contract-change line (2026-12-10). It records the CLI
   as built (`smoke, transcribe, restitch, compare, analyze, recheck, batch`), that Pass 2 runs on Claude, that the
   bronze load moved to #3076, and that Gemini batch submit/collect were not built. The original text is unchanged.
6. **Topic labels (fixed).** Topic chips take their names from `dbt_project/seeds/curated_topics.csv` by `query_id`, so
   `water-fluoridation` shows "Water fluoridation" and `local-taxation` shows "Local taxation". Test:
   `test_topic_names_come_from_the_curated_topic_seed`.

### Nits
1. **Duplicated prices (fixed).** The `PRICES` dicts are gone from both modules. `meeting_pass2` reads `prices.yaml`
   and raises if a model has no sourced price.
2. **`same_speaker` (fixed).** The docstring now says only the speaker number is compared, not the slice.
3. **Unused `PRICES["batch"]` (fixed).** Removed with the dict. `gemini_rates(mode)` reads the interactive or batch
   entry from `prices.yaml`.
4. **Vote on an unlisted item (fixed).** It now produces the problem "vote on X, which is not in items", which
   escalates, and it stays out of `outcomes`.

### Re-check of the head (43aaca694)
| Lens | Refuted? | What is left |
|---|---|---|
| cost-cap | yes | A settled request's id isn't removed, so a billed dropped-and-retried POST drops out of `spent_on_disk` and a batch can pass the cap by about one slice's worst case each time |
| privacy | yes | A bare full name at the start of a quote (or after yes/um/okay) leaks when no name was heard; a one-word heard name exposes the surname |
| outcome-and-labels | yes | Conflicting duplicate votes on one item, and a non-object or dict `votes`, pass with no note |

### Round 4: the three gaps (2026-12-10)
| Gap | Fix | Test |
|---|---|---|
| cost-cap | `PendingRequests` lists only unsettled ids; `settled(interaction_id=...)` removes the settled one, so a dropped-and-retried POST stays at its worst case on disk for good. A slice over its reserved worst case stops the run after it is saved (exit 4; batch status `stopped_over_worst_case`). Standalone `analyze` counts `spent_on_disk([video_id])`; a batch hands it the whole cap and its spend | `test_a_dropped_post_stays_counted_after_the_retry_is_settled`, `test_a_slice_over_its_worst_case_stops_the_run`, `test_standalone_analyze_counts_what_the_video_already_cost`, and the dropped-request and batch tests now check the disk |
| privacy | A full name (optional middle initial) opening a non-official's quote, after an optional filler word, before `,` `.` or `:` is cut to "First L." with no heard name needed; a one-word heard name is a first name ("Jane Doe" -> "Jane D."), still a surname after a title | the round-4 tests in `test_pass2_review.py`, with false positives (City Council, Tuscaloosa County, Mr. Chairman, Data Centers, Public Works) and official/staff quotes unchanged. On the 193 kept quotes on disk (104 shown), none changes: no real quote opens with a capitalised pair, and the one one-word heard name isn't followed by a surname |
| outcome-and-labels | `votes` not a list, a vote not an object, and two votes on one item that disagree each record a problem and escalate; disagreeing votes leave the item `unclear` | four new tests in `test_meeting_pass2.py`. Offline on 72 saved answers: one Haiku answer (`lyDaKVSvZD8`, I8: unclear vs passed) would now escalate |

### Final gaps (2026-12-10)
Fixed in this round (6f9bfc615, all 1087 tests pass offline on fakes, no paid call, no run):
- **Cost cap (finding 1).** `PendingRequests` lists only unsettled ids, so a dropped-and-retried POST stays counted
  at its worst case once the retry settles. A slice over its reserved worst case stops the run (exit 4, batch status
  `stopped_over_worst_case`). Standalone `analyze` counts the video's earlier spend. The verifier ran 384 fake-API
  runs over every drop pattern of the first 6 POSTs, plus crash and rerun cases: the cap held in all of them and
  `spent_on_disk` never fell below the bill. Not refuted.
- **Privacy on the review page (finding 3).** A full name opening a non-official's quote is cut to "First L." with no
  heard name needed, and a one-word heard name is treated as a first name. The common shapes are closed; on the 193
  kept quotes on disk nothing changes. Refuted only on rarer shapes (minor).
- **Outcomes (finding 4).** A `votes` that is not a list, a vote that is not an object, and two votes on one item that
  disagree each record a problem and escalate; the item becomes `unclear`. Refuted only on documentation (minor).

Left for follow-up, each an `action-item` issue linked here:
- #3082 rarer name shapes the review-page cut misses (no punctuation, dash, middle name, suffix, title, possessive,
  heard-name forms) and titles or stock phrases it cuts by mistake (privacy verdict, minor).
- #3083 say why two real outcomes on one item (amendment then main motion) go to Sonnet and review; `lyDaKVSvZD8`
  I8 waits on the owner for a paid rerun (outcomes verdict, minor).
- #3084 cost-cap edges not reachable with real timing: same-second rerun overwrites the pending file, an incomplete
  slice skips the worst-case stop, the stop does not hold across a rerun, `smoke` ignores earlier spend (cost-cap
  verdict, not refuted, minor).
- #3085 served quotes from public speakers need a name filter in dbt before `public` in #3076's marts. The regex on
  the review page is for a local page only and is not enough for a served path.

No blocking refutation remains: every verifier verdict is minor, and nothing in this PR is served or starts a paid run.

## Verdict
approve-with-nits (updated 2026-12-10, final round at 6f9bfc615). All findings are fixed or reduced to minor gaps,
and each gap left has an `action-item` issue (#3082, #3083, #3084, #3085). Merging adds code only: nothing is served
and no paid run starts. #3085 must land with #3076, before any Pass 2 quote reaches `public`.
