---
title: LLM Evals
description: Unified evaluation suite, closed-loop golden meeting promotion, free-text neutrality/safety rubric, and prompt-change CI gating.
---

# LLM Evals

CommunityOne runs a six-part evaluation suite (`python -m llm.eval.suite`) that gates prompt, model, and classifier changes across the repository (issue [#5606](https://github.com/getcommunityone/open-navigator/issues/5606)).

## Quick start

```bash
# Run every eval gate and print a Markdown scorecard
python -m llm.eval.suite --gate --markdown

# Score a Part 1 analysis run against golden meetings and append a versioned history row
python -m llm.eval.suite --analyses data/cache/my_run --record eval_history.jsonl --json
```

## What the suite checks

| Suite | Module | Gate |
| --- | --- | --- |
| `golden_meetings` | `llm.eval.score_golden` | Every shipped meeting in `packages/llm/src/llm/eval/golden/` has `checked_by`, `checked_on`, and `source_url` (and scores optional `--analyses` runs on decision recall, verbatim quotes, amounts, speakers, and schema). |
| `reviewed_promotion` | `llm.eval.promote_reviewed` | 100% of human-reviewed production corrections in `dbt_project/seeds/reviewed_meeting_summary.csv` have a matching golden regression file under `eval/golden/`. |
| `text_rubric` | `llm.eval.text_rubric` | Free-text summaries, headlines, digests, and chat answers pass `AGENTS.md` neutrality (#4493), content safety (#4997), privacy/PII redaction, and factual contradiction / quote-grounding checks, plus 4 negative sentinel tests. |
| `speaker_stance_gold` | `llm.typesafe.speaker_stance_gold` | Released topics pass `>= 85%` clear accuracy with `0` for/against swaps across committed rounds 1 and 2. |
| `news_headline_gold` | `llm.typesafe.screen_news_headlines` | Committed headline screening gold matches pinned `QUESTION_VERSION` and passes `>= 85%` accuracy. |
| `side_reasons_check_set` | `llm.claude.side_reasons_agreement` | Hand-labelled check set holds at least `50` scored rows (and scores optional `--side-reasons-tags` against the `85%` gate). |

Every run automatically stamps all `prompts/*.md` SHA-256 versions (`name@sha12` via `llm.prompt_version`), git SHA, and runtime.

## Closed-loop production feedback

When a person verifies a transcript and adds a corrected summary row to `dbt_project/seeds/reviewed_meeting_summary.csv`, promote it into `packages/llm/src/llm/eval/golden/`:

```bash
python -m llm.eval.promote_reviewed --write
python -m llm.eval.promote_reviewed --check
```

CI runs `--check` through `python -m llm.eval.suite --gate` so newly reviewed production errors cannot be left out of the regression set.

## Prompt-change CI workflow

`.github/workflows/llm-evals.yml` runs automatically on every push and pull request touching `prompts/**`, `packages/llm/src/llm/**`, `packages/llm/tests/**`, or `dbt_project/seeds/reviewed_meeting_summary.csv`:

- **Deterministic gate (`eval-gate`):** Free, offline, runs `python -m llm.eval.suite --gate --markdown` (published to the GitHub Actions Step Summary) plus the eval pytest suite.
- **Opt-in live-model smoke check (`live-model-smoke`):** Triggered only via manual `workflow_dispatch` with `run_live_eval=true` (capped at 3 golden meetings, respecting `AGENTS.md` paid-compute rules).
