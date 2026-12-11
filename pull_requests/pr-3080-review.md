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

## Verdict
approve-with-nits. Nothing blocks the merge, since it adds code only and starts no paid run. Before the next paid
batch, fix findings 1 and 2 (the cap must hold on real spend and price audio at its own rate), and before the review
page is shared, finding 3. Findings 4 to 6 can follow as `action-item` issues.
