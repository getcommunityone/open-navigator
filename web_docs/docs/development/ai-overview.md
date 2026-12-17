---
sidebar_position: 1
title: How CommunityOne Navigator uses AI
description: Where CommunityOne Navigator uses language models, what "noise" in a model's context means, and how model runs are traced (the usage log and MLflow traces).
---

# How CommunityOne Navigator uses AI

CommunityOne Navigator uses language models to read public meeting records and pull out what was decided. Everything a model
produces that reaches the site has to trace back to the real record, with a verbatim quote as evidence
(`CLAUDE.md`, "No Fabricated Data"). This page says where models are used, explains one idea that comes up often,
**noise**, and describes how model runs are recorded and traced.

## In short

- **Gemini reads meeting transcripts** and writes the decisions, quotes, dollar amounts and speakers the site shows.
  It's the main use, and it's billed per call.
- **Jev screens transcripts** before Gemini, cheaply, to skip videos with nothing to analyze. It returns labels and
  probabilities, never text.
- **Noise** is anything in the model's input that doesn't help answer the question. It makes answers worse and costs
  money, so we work to keep it out.
- **Compaction** is what happens when a long conversation with a model outgrows its context: older turns are
  replaced by a summary. Details can be lost, so anything that matters is written to a file, an issue or a PR, not
  left only in the conversation.
- **Tracing** records what went into each model run and what came out. Today we record one usage row per model call
  and the prompt version, and one MLflow trace per analyzed meeting
  ([#451](https://github.com/getcommunityone/open-navigator/issues/451)), whose ID is in the analysis's meta file.

## Where we use models

| Use | Model | What it produces | More |
|---|---|---|---|
| Transcript analysis | Gemini (flash-lite first, flash on failure) | Decisions, quotes, amounts, speakers, themes as JSON | [Transcript analysis cost](./transcript-analysis-cost.md) |
| Transcript screening | TypeSafe Jev | Meeting kind, "any decision?", "data center mentioned?" as probabilities | [Jev transcript screening](./jev-transcript-screening.md) |
| Alternative analysis provider | DeepSeek | Decisions and classifications with a lighter prompt; priced by time of day | `packages/llm/src/llm/usage/prices.yaml` |
| Policy questions | Sentence embeddings and clustering | Groups of similar decisions and questions | `packages/llm/src/llm/policy_questions/` |
| Speaker diarization, local generation | WhisperX, Gemma on a GPU | Who spoke when; local text generation | [GPU compute decisions](./gpu-compute-decisions.md) |
| Coding agents | Claude and others | Code changes, reviews | `AGENTS.md`, `CLAUDE.md` |

The prompt for transcript analysis is `prompts/policy_analysis_part_1.md`, versioned in git. Every analysis row records
which version of it was used (`prompt_version`, a hash of the prompt's text).

## What "noise" means

A model answers from what's in front of it: the prompt plus whatever we put with it (a transcript, a table, search
results). We call that its **context**. **Signal** is the part of the context that helps answer the question.
**Noise** is everything else.

Noise isn't harmless filler. A model spreads its attention over the whole input, so the more irrelevant text there is,
the more likely it is to miss the part that matters, mix up two similar things, or confidently use the wrong one.
And every word of noise is billed.

Examples from this project:

- **A long meeting with a short decision.** A three-hour council video where the vote on a rezoning takes ten
  minutes. The other 170 minutes (roll call, public comment on other items, a proclamation) are noise for the
  question "what did they decide about the rezoning?"
- **One big prompt for every meeting.** The analysis prompt is about 35 KB. A two-minute ribbon-cutting gets the same
  instructions as a budget hearing; most of them don't apply.
- **Two names that look alike.** `jurisdictions_count` counts Census geographies; `governments_count` counts local
  governments. Put both in front of a model without their definitions and it may use the wrong one. That's noise
  through ambiguity, sometimes called a clash.
- **Stale or raw data.** A table last rebuilt months ago, or a raw `bronze` table next to the cleaned `public` one,
  looks just as valid to a model as the right one.
- **Agents reading everything.** A coding agent that reads a large log or data dump instead of the schema fills its
  context with noise and has less room for what matters. That's why `CLAUDE.md` says to read schemas, not raw files.

How we reduce it:

- **Cut at units of meaning.** Transcripts are split at caption segments, not at an arbitrary character count.
- **Screen first.** Jev drops videos with no decision in them before the expensive model sees them.
- **Read the governed layer.** Models and the API read the `public` schema, not raw tables.
- **Say what each field means.** dbt schema files describe every column, so the definition travels with the data.
- **Say how fresh it is.** [Data freshness checks](./data-freshness.md) flag stale tables.

The six principles behind this are in [Context engineering](./context-engineering.md).

## Compaction

A model can only hold so much text at once (its context window). A long session with a coding agent, hours of
reading files, running commands and talking, fills it up. When that happens the tool **compacts** the conversation:
it replaces the older part with a summary and carries on. Claude Code does this automatically.

Compaction keeps a session going, but a summary isn't the original:

- **Exact wording is gone.** Error messages, command output, numbers and quotes are paraphrased or dropped.
- **Details fall out.** A side finding, a caveat or a decision made early in the session may not survive.
- **Summaries can drift.** Something that was tried and failed can read like something that was done.

How we work with it:

- **Write down what must survive.** Findings become issues, decisions go in a page under
  `web_docs/docs/development/`, and verification goes in the PR description (`AGENTS.md`, "Log what you find, as you
  go"). A fact that lives only in the conversation can be lost at the next compaction.
- **One unit of work per session.** When a piece of work is finished, record what's durable and start a fresh session
  for the next one, rather than letting one session run until it's compacted several times
  (see "Context hygiene" in the [cleanup roadmap](./cleanup-roadmap.md)).
- **Check, don't trust the summary.** After a compaction, re-read the files, the branch and the PR before acting on
  what the summary says happened.
- **A summary is never evidence.** What the site shows must quote the record verbatim (`CLAUDE.md`, "Show the Match
  Evidence"). A meeting's AI summary is shown as an AI summary (for example on the meeting compare page, next to the
  official minutes); the quotes on result tiles are passages from the record itself.

The data pipelines don't compact. A long transcript is split into chunks at caption-segment boundaries, and screening
keeps or skips whole meetings, so nothing the site quotes is ever a model's summary of a summary.

## Tracing model runs

A **trace** is the record of one run: what went in (which transcript, which chunks, which prompt version), which model
answered, how long each step took, how many tokens it used, and what came out. With traces you can answer "why did
the analysis of this meeting say that?" and compare two prompt versions on the same meetings, instead of judging by
reading outputs. A trace is made of **spans**, one per step, nested inside each other.

<details>
<summary>What we record today</summary>

| Record | Where | What it holds | What it doesn't |
|---|---|---|---|
| Usage log | `packages/llm/src/llm/usage/`, loaded into `bronze.bronze_llm_call` | One row per model call: model, API mode, token counts, latency, attempts, success, run ID, and labels (stage, video, jurisdiction). `python -m llm.usage.report` prices them | Inputs and outputs. By design only fixed labels can be logged, so a prompt or transcript never lands in it |
| Prompt version | `bronze.bronze_events_analysis_ai.prompt_version`, each analysis's meta file (`prompt_sha256`) | Which prompt text produced each analysis | Older analyses say `@unrecorded` |
| Jev screens | `bronze.bronze_transcript_screen_jev` | Each screen's answers, chunk counts, tokens and `question_version` | |
| MLflow traces (agents) | `packages/agents/agents/mlflow_base.py` | Spans per agent run and request (`mlflow.start_span`), LangChain autologging, for the Databricks agent classes | |
| MLflow traces (transcript analysis) | `packages/llm/src/llm/tracing.py`, the store in `MLFLOW_TRACKING_URI`; trace ID in the meta file as `mlflow_trace_id` | One trace per analyzed meeting: transcript load, the model call (model, prompt file and hash, token counts), parse and save, with timings | Transcript and response text, unless the run sets `LLM_TRACE_TEXT=1`. Never keys or tokens |

See [LLM usage tracking](./llm-usage-tracking.md) for the usage log.

</details>

<details>
<summary>MLflow traces for transcript analysis</summary>

Built in [#451](https://github.com/getcommunityone/open-navigator/issues/451), in `packages/llm/src/llm/tracing.py`:

- **One trace per analyzed meeting.** `process_one_video` (the interactive run, `python -m
  llm.gemini.meeting_transcript_policy`) opens a root span `transcript_analysis` with the video, jurisdiction and
  whether a Jev gate was set, and inside it spans for `transcript_load`, `llm_call` (model, prompt file, prompt
  SHA-256, token counts, whether the transcript was chunked) and `parse_and_save`. A Gemini batch collect
  (`python -m llm.gemini.batch_backlog collect`) writes one trace per collected result, with the result's model,
  tokens and the save step; the call itself ran on Google's side.
- **Jev screening** happens before a video is picked (`--skip-jev-below`, `--skip-jev-meeting-below`), so a skipped
  video has no trace. The trace of an analyzed meeting records whether a Jev gate was on (`jev_gate`) and
  `jev_decision`: `kept` (the gate was on and let it through) or `not_screened`.
- **Outcome** on the root span: `analyzed`, `no_transcript` or `transcript_only`. A `--transcript-only` run writes no
  analysis meta file, so its trace id isn't stored anywhere but the store.
- **The trace ID goes into the analysis's meta file** as `mlflow_trace_id`, so any analysis leads back to its run.
- **Where traces go:** MLflow's own `MLFLOW_TRACKING_URI` (for example `sqlite:///mlflow.db`, `file:./mlruns`, or
  `databricks`). Nothing in our code sets it.
- **Off switch:** `LLM_TRACING=0`. Tracing is also off when MLflow is not installed (it comes with the workspace
  through `communityone-agents`; `communityone-llm` doesn't depend on it). A tracing error is logged at debug level
  and never stops an analysis.
- **What a trace holds:** IDs, sizes, model names, prompt versions, token counts and timings. Transcript, prompt and
  response text are recorded only as character counts unless the run sets `LLM_TRACE_TEXT=1`. Attributes whose name
  looks like a credential (`api_key`, `token`, `password`, `secret`, `authorization`, `cookie`) are always dropped;
  token counts are kept.
- **Tests:** `packages/llm/tests/test_tracing_451.py` writes traces to a temporary SQLite store and reads them back.

Still to do: scoring runs against a fixed set of checked meetings
([#446](https://github.com/getcommunityone/open-navigator/issues/446)), so a prompt or model change gets a number,
not an opinion.

</details>
