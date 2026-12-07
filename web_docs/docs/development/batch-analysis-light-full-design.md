---
sidebar_position: 40
title: Batch analysis light vs full
description: Run all covers stages 1–5 (through reports light); analysis/reports full are opt-in with multi-select eligibility filters (#755).
---

# Batch analysis light vs full

Decision draft 2026-11-22. Parent issue
[#755](https://github.com/getcommunityone/open-navigator/issues/755). Builds on
[Jev-light cascade](./jev-light-cascade-design.md) and today’s Batch Job Status
stages / Run all.

## Problem

**Run all** and the stage list treat Gemini analysis + reports as one pass.
Operators want cheap **light** coverage on every captioned video in the funnel,
and expensive **full** analysis/reports only on a **chosen subset** (multi-select
filters such as has-decisions and interestingness). Full must not run by
default.

## Decision

### Stages (seven)

| # | Stage | Launch step (API) | In **Run all**? |
|---|--------|-------------------|-----------------|
| 1 | Discover | `discover` | Yes |
| 2 | Videos | `catalog` | Yes |
| 3 | Transcripts | `captions` | Yes |
| 4 | Analysis light | `analyze-light` | Yes |
| 5 | Reports light | `reports-light` | Yes |
| 6 | Analysis full | `analyze-full` | **No** |
| 7 | Reports full | `reports-full` | **No** |

**Run all** = stages 1–5 only (`discover`, `catalog`, `captions`,
`analyze-light`, `reports-light`), started **in parallel** as five separate
launches (#763) — each with its own log / Stop / VPN auto-resume — not a
sequential shell chain. Analysis/reports full stay opt-in.

**Reports never re-bill (#1634).** `reports-light` / `reports-full` run `meeting_transcript_policy --part-2-only`.
That run skips an analysis whose `03_reports/` file already exists and is non-empty (log line
`Skip <file>: report exists`), and `--limit N` counts only the files that still need a report, so each run makes
progress instead of redoing the same N. `--force-reports` regenerates (and bills again) on purpose.

**Discover's Last activity** is the latest of two stamps on the scraped-jurisdiction tables
(`bronze.bronze_jurisdictions_counties_scraped`, `bronze.bronze_jurisdictions_municipalities_scraped`):
`discovered_at`, when a channel was found, and `channel_checked_at`, the last time a Discover run tried that
jurisdiction, whatever came of it. `discover --load` stamps `channel_checked_at` after each county it searches
(`load_missing_county_channels.py`) and after each channel it loads (`load_youtube_for_jurisdiction.py`), so the
column moves while the run works (#770). Before #770 it read `discovered_at` only, which that run never writes, so it
could say "23h ago" while counties were loading.

**Each** (per-jurisdiction) stays catalog/captions/light-oriented unless we
explicitly extend it later; it does **not** run full by default.

### Light vs full (product meaning)

| | Light | Full |
|---|--------|------|
| Prompt | `policy_analysis_lite.md` (or successor short Part 1) | Current `policy_analysis_part_1.md` (deep) |
| Report | Short digest / lite Part 2 (or truncated Part 2) | Current `policy_analysis_part_2.md` |
| Model | DeepSeek (`deepseek-flash`, set by `LIGHT_MODEL`); no Gemini call (#774) | Paid Flash (or configured full model) |
| Stamp | Prefer distinct paths or metadata so stage counts split (see Contract) | Distinct from light |
| Who | Broad transcript set (Jev meeting gate still allowed) | Subset of videos that already have **analysis light**, matching filter checkboxes |

### Full eligibility — multi-select checkboxes

On **Analysis full** and **Reports full** Run controls, show a **multi-select
checkbox group** (not a single dropdown). Operator may check zero or more;
**OR** semantics across checked filters (match any). Unchecked filters are
ignored.

**v1 filter keys (checkbox labels):**

| Key | Checkbox label | Default checked? | Match rule (v1) |
|-----|----------------|------------------|-----------------|
| `has_decisions` | Has decisions | **Yes** | Jev `has_decisions_p ≥ 0.5` **or** light analysis already extracted ≥1 decision |
| `interestingness` | High interestingness | **Yes** | Among light-analyzed videos in scope, `interestingness_score` in top **20%** **or** score ≥ tunable floor (seed/env; document default in schema) |
| `data_center` | Data-center mention | Yes if Filter cohort is `data_centers`; else No | Jev `mentions_data_center_p ≥ 0.5` |
| `force` | (later) Force video list | No | Explicit IDs — out of v1 UI |

**Require light first:** full never selects a video without a successful
**analysis light** stamp (except a future force list).

**Reports full:** only videos with **analysis full** (and still satisfying the
same checkbox set if re-applied, or inherit the set from the last analyze-full
launch stored on the launch meta).

**Empty selection:** if the operator unchecks all boxes, disable Run (or no-op
with a clear message) — do not interpret as “everyone.”

### UI sketch (Batch Job Status)

- Stage list shows all seven rows; 6–7 have **Run** but are **not** driven by
  Run all.
- Expanding 6 or 7 reveals:
  - Checkbox group (multi-select) with the v1 filters above
  - Short helper: “Full runs only on videos that already have analysis light and
    match any checked filter.”
  - Run button for that step only
- Persist last checkbox set in `localStorage` (per browser) so re-clicks keep
  defaults; send selected keys on `POST /api/batch-jobs/launch` as
  `full_filters: string[]`.

### Launch contract

```http
POST /api/batch-jobs/launch
{
  "step": "analyze-full",
  "states": ["AL", ...],
  "cohort": "data_centers",
  "n": 25,
  "parallel": 4,
  "full_filters": ["has_decisions", "interestingness"]
}
```

- `full_filters` required (non-empty) when `step` is `analyze-full` or
  `reports-full`; ignored otherwise.
- `analyze-light` / `reports-light` ignore `full_filters`.
- Shell / CLI: map light to `--prompt-file …/policy_analysis_lite.md` and a
  light report prompt; full to current Part 1 / Part 2; apply SQL/Jev filter
  from `full_filters` before the video loop.

### Stage progress

- **Analysis light / reports light:** count `policy_analysis_at` /
  `policy_report_at` (lite Part 1 / Part 2). Denominator for analysis light =
  transcripts in scope; for reports light = analysis light in scope.
- **Analysis full / reports full:** count `policy_*_full_*` only. Denominator for
  analysis full = transcripts in scope (same grain as light — pre-split deep
  Part 1 rows often have no light stamp after #766 reclassify); for reports
  full = analysis full. New full runs still require light first at launch time.
- **Pre-split deep Part 1** (`prompts/policy_analysis_part_1.md`) that landed on
  light columns before #755 must be reclassified onto full stamps
  (`python -m llm.gemini.reclassify_policy_tier_stamps`, #766) so Analysis light
  % is not the old full-job coverage.
- Do **not** invent counts (No Fabricated Data).

### Out of scope (follow-ups)

- Blurb-only Jev stage (#705) as a separate stage 3.5
- Force-ID UI
- Auto-scheduling full after light
- Changing interestingness formula (use existing `item_interestingness`)

## Alternatives considered

1. **Single analyze step + mode flag** — easier to mis-click full; weaker stage
   progress. Rejected for operator clarity.
2. **Hard-coded Jev-only full gate** — no interestingness checkbox. Rejected;
   operators want multi-select choices.
3. **Keep today’s Part 1+2 as “light”** and add full later — faster ship but
   wrong names on the dashboard. Rejected once Run all is redefined as 1–5.

## Done when (implementation)

- [x] Design this page linked from #755
- [x] Seven stages on Batch Job Status; Run all = 1–5
- [x] Full Run UI = multi-select checkboxes with v1 defaults
- [x] Launch API accepts `full_filters`; full steps refuse empty selection
- [x] Light/full stamps distinguishable in stage report (`policy_*` vs `policy_*_full_*`, migration 114)
- [x] Docs + tests for filter OR semantics and Run all composition

## Update 2026-11-23 — light tier runs on DeepSeek (#774)

Analysis light and Reports light no longer call Gemini. `youtube_run_priority_states_last_n.sh`
passes `--model "$LIGHT_MODEL" --part-2-model "$LIGHT_MODEL"` to
`llm.gemini.meeting_transcript_policy` when the tier is `light`, and `LIGHT_MODEL` defaults to
`deepseek-flash`. The full tier is unchanged. When every model in a run is `deepseek-*`, the
policy script skips its Gemini key probe, so Gemini billing exhaustion (HTTP 402) cannot stop
a light run. The Jev gate (`--skip-jev-meeting-below`) still applies where it already did.

Needs `DEEPSEEK_API_KEY` in `.env`. To put light back on Gemini, set `LIGHT_MODEL=` (empty) or a
`gemini-*` id in the environment that launches the job.

## Update 2026-12-04 — a Gemini 402 stops the analyze stage (#773)

When a stage does call Gemini (the full tier, or light with `LIGHT_MODEL` set to a `gemini-*` id) and the prepaid
credits are gone, the stage stops at the first jurisdiction instead of trying every one:

| Where | What happens |
|---|---|
| `python -m llm.gemini.meeting_transcript_policy` | The key check raises `GeminiBillingExhausted` (`llm.gemini.genai_text_client`). `main` prints one line, `Gemini prepaid credits depleted (402); add credits in AI Studio`, and exits with code `4`. No traceback. |
| `analyze_one` in `youtube_run_priority_states_last_n.sh` | On exit `4` it writes the stop file and prints `STOP: Gemini billing exhausted (402); skipping the remaining jurisdictions` once. Exit `1` still prints the "skipped" warning, and any other code "failed". |
| `run_analyze` | Starts no new jurisdiction once the stop file exists, `PARALLEL` workers included (workers already running finish). It removes a stop file left by an earlier run before it starts. It waits for a free slot by counting the workers still running (`jobs -rp`), not by assuming each `wait -n` freed one, so no more than `PARALLEL` run at once (#2369). |
| `analyze_one`, before calling the interpreter | Returns without calling it when the stop file exists, so a worker whose start raced the stop makes no paid call (#2369). |
| `each` | Captions go on for the remaining jurisdictions; their analysis and reports are skipped. |
| Batch Job Status | The Billing banner (#765) matches both lines (`_BILLING_EXHAUSTED_RE` in `api/routes/batch_jobs.py`). |

The stop file is `$RUN_DIR/analyze_billing_stop` when `RUN_DIR` is set, else
`${TMPDIR:-/tmp}/analyze_billing_stop.<pid of the run>`, so the analyze and reports stages of one Run all, which are
two processes, do not stop each other. Exit `4` covers the key check only: a 402 that first appears in the middle of a
jurisdiction is still reported by that run's own error handling.

Tests: `tests/test_analyze_billing_stop_773.py` runs the two shell functions with a stand-in interpreter, including a
`wait -n` that returns before any worker ends (the CI failure in #2369);
`packages/llm/tests/test_billing_exhausted_exit_773.py` covers the exit code and the line.

## Update 2026-11-29 — Discover kept stopping with an empty log (#1569)

Three things made step 1 · Discover look dead:

- **VPN route flaps ended the crawl.** Under WSL mirrored networking the home default route (and
  sometimes the `0.0.0.0/1` tunnel route) drops out of `/proc/net/route` for a few seconds while
  Surfshark is still connected. `scrapers.youtube.vpn_guard.require_vpn` failed closed on that one
  read, so a multi-hour discover run exited 5 (`no home default route found to compare against;
  tunnel=eth2, home=none`). `require_vpn` now re-checks a failed verdict every
  `VPN_FLAP_POLL_SECONDS` (default 15) for up to `VPN_FLAP_GRACE_SECONDS` (default 90; `0` restores
  fail-fast) before it raises. It sends no YouTube request while it waits, and still exits 5 when
  the VPN stays down.
- **The stall watchdog ignored discover's log.** Launch-log lines carry local wall time with no
  offset, while `started_at` is UTC; they were compared as strings, so a busy discover launch counted
  as "no activity" and was reaped an hour after it started. Log times are now read as local time and
  compared as UTC datetimes.
- **A fresh or auto-resumed launch showed "No log for this step yet".** Every launch log now starts
  with `[launch] <local time> step=<step> resume=<n> states=<n> cohort=<cohort>`, written before the
  process starts, and the panel says "Launched — waiting for the first output" while the log has no
  output yet.
