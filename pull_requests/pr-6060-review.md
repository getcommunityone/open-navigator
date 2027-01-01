---
pr: 6060
branch: fix/6059-load-pass2-batch-stamp
title: "fix(pass2): accept batch hash suffix in load_pass2 report filenames"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: research-subagent
head_sha: 0d9cc8e0da7f54e0451f44853041f5d6689e0451
verdict: approve-with-nits
---

# PR Review: fix(pass2): accept batch hash suffix in load_pass2 report filenames (#6059)

## Summary
This change widens `_STAMP` in `packages/llm/src/llm/claude/load_pass2.py` from `-(\d{8}T\d{6}Z)-report\.json$` to `-(\d{8}T\d{6}Z)(?:-[A-Za-z0-9]+)?-report\.json$` so batch-collected reports produced with `audio_extract._run_stamp()` (`<YYYYMMDDTHHMMSSZ>-<pid><uuid4[:4]>`) load into `bronze.bronze_meeting_pass2`, and adds an offline regression test in `packages/llm/src/llm/claude/tests/test_load_pass2.py`. The regex is safe and strictly tighter than `meeting_pass2._stamp()`. No blocking issues found; verdict is **approve-with-nits**.

## Scope of Change
- Files changed: 2 (`+33 / -2`)
  - `packages/llm/src/llm/claude/load_pass2.py` (+2 / -2)
  - `packages/llm/src/llm/claude/tests/test_load_pass2.py` (+31 / -0)
- Areas touched: `packages` (`llm`)
- Commits: `0d9cc8e0d fix(pass2): accept batch hash suffix in load_pass2 report filenames (#6059)`
- Range reviewed: `origin/main...HEAD`

## Direct Answers to Review Questions
1. **Regex safety (`_STAMP`):** Safe for both standard (`pass2-v1-20261210T235106Z-report.json`) and suffixed (`pass2-v5-20270101T221453Z-<pid><hex4>-report.json`) filenames. Non-capturing optional suffix keeps `m.group(1)` strictly the 16-char UTC timestamp, anchored with `$`, allowing one alphanumeric segment (`[A-Za-z0-9]+`). Invalid calendar dates still fail `datetime.strptime`.
2. **Same-second PK collisions:** Possible only if two reports for the same `(video_id, prompt_version)` land in the same UTC second with different `<pid><hex4>` suffixes; rare in practice and acceptable without changing the bronze table PK.
3. **Privacy / neutrality / content-safety / contract regressions:** None.
4. **Unit test coverage:** Covers the exact regression (`run_at_from_name()` and `collect()`) and a missing-stamp negative case (`pass2-old-report.json`).

## Scans (secrets, fabricated data, personal data, privacy/ethics, neutrality, content safety, destructive changes)
- Secrets: clean
- Fabricated data: clean (test fixture only)
- Personal data: clean
- Privacy and data ethics: clean
- Nonprofit and neutral: clean
- Content safety: clean
- Destructive or bulky data changes: clean

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/claude/load_pass2.py:48` & `load_pass2.py:191-207` — If two reports exist for the same `(video_id, prompt_version)` in the same UTC second with different `<pid><hex4>` suffixes, `execute_batch` applies last-write-wins (which can bump `loaded_at` on reruns if payloads differ). Consider logging or deduplicating only if seen in practice.
- `packages/llm/src/llm/claude/load_pass2.py:126` — Docstring is 167 chars and says "batch-collected"; `audio_extract._run_stamp()` appends `{os.getpid()}{uuid.uuid4().hex[:4]}` to all `_run_stamp()` calls, not solely batch-collected files.
- `packages/llm/src/llm/claude/tests/test_load_pass2.py:64-67` — Optional negative case for malformed/multi-hyphen suffix (`pass2-v5-20270101T221453Z-a-b-report.json`).

## Verification
- `PYTHONPATH=/home/developer/projects/on-6059/packages/llm/src pytest packages/llm/src/llm/claude/tests/test_load_pass2.py tests/test_brand_name.py -q` — 16 passed.
- `ruff check packages/llm/src/llm/claude/tests/test_load_pass2.py` — clean.
- Required GitHub CI checks verified green before merge.

## Verdict
`approve-with-nits` — safe to merge once required GitHub CI checks are green.
