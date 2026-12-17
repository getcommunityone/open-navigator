---
title: Gemini API keys, free first
description: The order Gemini keys are tried in (free before paid, each day), how to tag a key, how to check its tier in AI Studio, and the state file that remembers which keys ran out.
---

# Gemini API keys, free first

Every Gemini caller (`llm.gemini.audio_extract`, `llm.gemini.genai_text_client` and the batch runner) takes its keys
from one place, `llm.gemini.keys` (#3127). The free keys are used first each day, and the paid ones only after the
free ones have run out.

## The order

1. Keys are every `GEMINI_API_KEY_n` set in `.env`, for any whole number `n`, with no upper limit
   (`configured_key_numbers()`). Until #3592 both pools stopped at key 10, so key 11 was never tried.
2. `GEMINI_KEY_TIER_n` tags key `n` as `free` or `paid`. A key with no tag counts as `paid`.
3. `ordered_keys()` lists the `free` keys first, then the `paid` ones, each group in number order.
4. A key that has run out is set aside, and the next key is tried.
5. Keys are used one at a time, never side by side (owner, 2026-12-16): start one process per run, not one per key.

## What sets a key aside

| The API answers | What we do |
| --- | --- |
| 429 `RESOURCE_EXHAUSTED` naming a per-day or free-tier quota (`PerDay`, `per day`, `free_tier`) | Set the key aside until the next midnight in America/Los_Angeles, when the daily quota resets, and use the next key. |
| 429 naming only a per-minute quota | Wait and retry the same key. Nothing is set aside. |
| 402, or a 429 that mentions credit | The prepaid credit is gone. Set the key aside until the next reset, so other processes skip it too. |
| Every key set aside | Stop with one message naming each key and when it comes back. No request is sent. |

## Tag a key

Add a line next to the key in `.env`:

```
GEMINI_API_KEY_5=...
GEMINI_KEY_TIER_5=free
```

A 402 sets a key aside whatever its tag says (on 2026-12-10 key 3, tagged `free`, answered 402 "prepayment credits depleted"); the tag only decides the order.

The tag is ours to keep right. On 2026-12-04 two keys tagged `free` turned out to be billed, so confirm a key's tier
in AI Studio before tagging it `free`.

## Check a key's tier in AI Studio

1. Open [AI Studio projects](https://ai.studio/projects).
2. Find the project the key belongs to (the key's page shows its project).
3. The project's billing column says "Free of charge" for a free-tier key, or shows a linked billing account or
   prepay balance for a paid one.
4. Tag the key to match. A project with billing linked is `paid`, whatever the key was created as.

## The state file

`data/cache/gemini_key_state.json` (override with `GEMINI_KEY_STATE_FILE`) holds the keys set aside:

```json
{"keys": {"GEMINI_API_KEY_3": {"reason": "daily_quota", "until": "2026-12-11T00:00:00-08:00"}}}
```

- `reason` is `daily_quota` or `no_credit`; `until` is the time the key is tried again.
- It holds key names only, never a key value. Nothing logs a key value either.
- The llm test suite removes provider keys for each test and puts them back after (`packages/llm/tests/conftest.py`,
  #4093). That includes every `GEMINI_API_KEY` and `GEMINI_API_KEY_n`, the tier tags, and the other model-provider
  keys. A failure report replaces a key value with `[redacted]`. `LLM_SKIP_DOTENV=1` still stops a CLI under test
  from reading `.env`. A test that needs a key sets a fake one itself.
- It is written to a temporary file and moved into place with `os.replace`, so two processes on the same day never
  read half a file. A missing or corrupt file counts as empty.
- Delete the file, or one entry, to try a key again before the reset (for example after a top-up).

## Which key paid for a call

Each `bronze.bronze_llm_call` row has `api_key_name` (`GEMINI_API_KEY_n`) and `api_key_tier` (`free` or `paid`), so
the daily report can split free from paid calls. Rows from before #3127 have both as null. The usage loader
(`python -m llm.usage.load_bronze`) adds the two columns with `ADD COLUMN IF NOT EXISTS`.
