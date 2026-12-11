---
pr: 3133
branch: feat/3127-gemini-free-keys-first
title: "feat(llm): Gemini tries free keys first each day, then paid (#3127)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (Claude Opus 5.5, /pr-review)
head_sha: 1ced54b0d78b41025745dd41cf12a93d95b5360a
verdict: approve-with-nits
---

# PR Review: feat(llm): Gemini tries free keys first each day, then paid (#3127)

## Summary

Gemini calls now try the free keys before the paid ones each day. `llm.gemini.keys` orders `GEMINI_API_KEY_1..10`
free first, then paid (an untagged key counts as paid), sorts a failure into one of four kinds (per-minute, daily
quota, no credit, other), and sets a run-out key aside until the next Pacific midnight in
`data/cache/gemini_key_state.json`. The audio pass (`audio_extract.post_with_free_keys_first`) and the text client
(`genai_text_client._generate_free_first`) both use it. Each usage row records the key's name and tier, never its
value.

## Scope of Change

11 files, +885/-44: `keys.py` (new), `audio_extract.py`, `genai_text_client.py`, `usage/calls.py`,
`usage/load_bronze.py` (ALTER ADD COLUMN IF NOT EXISTS), tests, and `web_docs/docs/development/gemini-keys.md`.

## CI Status

Required checks on `1ced54b0d` all pass: Backend Tests, API Types, Frontend Build, Documentation Build and PR
conventions. CodeQL raised one alert (`py/clear-text-storage-sensitive-data`, `usage/calls.py:223`), and it is a
false positive. `api_key_name` holds the environment variable's name (`GEMINI_API_KEY_8`), never the key: both
callers pass `ref.name` (text client) or `used_key = name` (audio). Alert 123 was dismissed with that reason.
Locally, 87 tests passed (test_keys, test_audio_extract, test_genai_text_client) and ruff is clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean (full diff scanned; key values never logged or stored, only names).
- Fabricated data in a served path: none. No `api/` or `web_app/src/` files touched.
- Personal data: none.
- Destructive data changes: none. The schema change is additive (`ADD COLUMN IF NOT EXISTS`). The state file is written
  atomically (mkstemp then os.replace).

## Strengths

- Free keys go first for every caller, audio and text, from one module.
- A no-credit key (402) is set aside, not retried, so out-of-credit keys never cause a loop.
- A per-minute 429 waits and retries the same key rather than burning through the paid keys.
- When every key is set aside, `GeminiKeysExhausted` is non-retryable and the message names the reset time.
- Keys 1 to 10 are read, so the free key 8 is used (test `test_free_key_above_seven_is_read_and_goes_first`).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

1. `classify_failure` treats any 429 that mentions the free tier, without a per-minute marker, as a daily quota. If
   Google words a per-minute free-tier 429 without "PerMinute", key 8 would be set aside until midnight too early.
   That fails safe (the paid keys keep running), but it costs free calls. Worth checking against the first real
   429 body we log.
2. The Gemini batch runner (#3121) doesn't use the key order yet. This is tracked there, not a gap in this PR.
3. No test covers the smoke run writing `api_key_name` and `api_key_tier` into the usage row end to end; the field
   plumbing is covered in `test_usage.py`. No paid call was made to prove it, by design.

## Verdict

**approve-with-nits**
