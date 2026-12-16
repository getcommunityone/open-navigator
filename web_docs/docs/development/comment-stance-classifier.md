---
title: Comment stance classifier
description: How each public-comment segment gets who spoke, their side on the topic question and their own question from a Claude Haiku call, with the checks, cost cap, eval and what is still to build.
---

# Comment stance classifier

Issue [#2990](https://github.com/getcommunityone/open-navigator/issues/2990), under the public-comment epic (#1232).

## Why

The keyword rules behind `meeting_comment.is_public_comment` flag 52,653 segments, but in a hand-labelled sample of
184 (#2967) only 66 (36%) were members of the public; the rest were officials, staff, applicants, votes and procedure.
Of the real public comments the rules gave a clear side for 10 of 66 (15%). The owner-approved Haiku pilot
(2026-12-09, 190 calls, $0.033) reached 92% accuracy on who spoke (precision 91%, recall 88%) and a clear side for 64%.

## The classifier

`python -m llm.claude.comment_stance` (`packages/llm/src/llm/claude/comment_stance.py`), prompt version
`comment-stance-v1`. One text-only call per comment segment to `claude-haiku-5-5` at effort low, with the topic
question and up to 600 characters (about 30 seconds) of the transcript before the segment.

It answers, per segment:

| Field | Values |
|---|---|
| `is_public_member` | `yes`, `no`, `unsure` |
| `topic_text` | the topic in a few words |
| `side` | `for`, `against`, `conditional`, `concerns_only`, `no_position` |
| `side_evidence` | the shortest exact quote from the segment that shows the side, or null |
| `asks_own_question` | true or false |
| `question_text` | the speaker's own question, paraphrased, with no names, or null |

**Checks in code, before an answer is kept:**

- A value off the lists above rejects the answer; the segment is asked again on the next run.
- `side_evidence` is kept only when its words appear, in order, in the segment itself (not the context). The stored
  quote is the segment's own text for that span. Otherwise it is dropped and logged.
- A speaker who isn't a member of the public keeps `no_position`: only the public's side is counted.
- `question_text` is dropped when `asks_own_question` is false, or when it holds a bracket (a `[name]` redaction), an
  email address or a phone number.
- The prompt forbids guessing sensitive traits or naming anyone (AGENTS.md, Privacy and data ethics).

**Output.** Each kept answer is one JSON line in `data/cache/comment_stance/` (never committed: it is derived from
captions), shaped like the bronze table below and keyed by (`comment_segment_id`, `prompt_version`). A segment already
classified under the current prompt version is never sent again, so a run can stop and resume.

**Cost.** `--dry-run` sends nothing and prints the expected and worst-case cost. A real run needs `--cap-usd`: before
each call its worst case (prompt at the input rate, 400 output tokens) is checked against the cap plus what the run
already paid. At the pilot's rates the full 52,653 segments are about 73M input and 3.8M output tokens, about $9 (about
$4.60 through the Batches API). **The full paid run starts only on the owner's explicit yes** (AGENTS.md, GPU and paid
compute).

```bash
python -m llm.claude.comment_stance classify --segments segments.jsonl --dry-run
python -m llm.claude.comment_stance classify --segments segments.jsonl --cap-usd 0.05 --limit 20
python -m llm.claude.comment_stance score --labels data/cache/eval/2967/labels.jsonl
```

**Input.** A JSON Lines file, one segment per line: `comment_segment_id` (= `meeting_comment.meeting_comment_id`),
`text` (the segment's caption text between its `start_seconds` and `end_seconds`), `context_before` and
`topic_question` (`topic_question`'s question for one of the segment's `topic_ids`). `meeting_comment` carries no
comment text, so the text is cut from the captions; segments flagged `possible_minor` are never exported.

## Eval

`score` compares the saved answers with the hand labels (`comment_segment_id`, `is_public_member` yes or no, `side`
for real public comments) and reports public-member accuracy, precision and recall, side agreement and the share of
real public comments with a clear side. It reads saved answers only: it never calls the model. Re-run it on every
prompt version change and record the scores here.

| Prompt version | Labelled | Public accuracy | Precision | Recall | Clear side | Date |
|---|---:|---:|---:|---:|---:|---|
| pilot (scratch script) | 184 | 92% | 91% | 88% | 64% | 2026-12-09 |
| `comment-stance-v1` | not run yet | | | | | |

## Bronze and dbt (next slices)

- `bronze.bronze_meeting_comment_stance_llm`: one row per (`comment_segment_id`, `prompt_version`), columns `model`,
  `is_public_member`, `topic_text`, `side`, `side_evidence`, `asks_own_question`, `question_text`, `input_tokens`,
  `output_tokens`, `classified_at`. A loader copies the JSON lines in.
- `meeting_comment_stance` (gold): PK `meeting_comment_id`, FK to `meeting_comment`, the latest prompt version's
  answer. `meeting_comment` and the topic counts use it where present and fall back to the rules elsewhere.

## Still to do

- The exporter that writes the input file from the captions (excluding possible minors), as a package CLI.
- The bronze loader and the dbt models above.
- The `comment-stance-v1` eval on the 184 labels (a small paid run, about $0.03, on the owner's yes).
- The full run, on the owner's yes.
