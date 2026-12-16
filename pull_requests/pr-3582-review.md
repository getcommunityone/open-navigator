---
pr: 3582
branch: test/3571-isolate-audio-test-key-state
title: "test(llm): isolate OpenPublica audio tests from saved key state"
author: feiiiiii5
reviewed_at: 2026-12-16
reviewer: claude (against the rubric; the owner also approved it on GitHub)
verdict: approve
---

# PR Review: test(llm): isolate OpenPublica audio tests from saved key state

## Summary
Closes #3571. One test file: each test gets its own Gemini key-state file and usage folder, and the key cache is cleared
before and after. No shipped code changes.

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The key values are the fakes already in the file.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- One blank line too many after the fixture.

## Test Coverage
`packages/llm/src/llm/gemini/tests/test_openpublica_audio.py`: 33 passed, merged with `main` on the machine where five of
them failed (16 Dec 2026). The four required checks are green.

## Verdict
approve
