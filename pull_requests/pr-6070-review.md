---
pr: 6070
branch: fix/6067-close-read-conn-before-encode
title: "fix(policy-questions): close read DB connection before embedding in match_official_frames"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: research-subagent
head_sha: 495d4cb027c12ac57bdab5296995c68c54924212
verdict: approve-with-nits
---

# PR Review: #6070 — fix(policy-questions): close read DB connection before embedding (#6067)

## Summary
Splits the single DB connection in `match_official_frames.main()` into a short-lived `read_conn` (closed via `finally` before CPU embedding) and a separate `write_conn` (opened only after embedding finishes and skipped on `--dry-run`, closed via `finally`). This prevents holding an `idle in transaction` read snapshot during local CPU encoding and avoids stale-connection failures on write. No blocking or should-fix defects were found.

## Scope of Change
- Files changed: 2 (+86 / -23)
  - `packages/llm/src/llm/policy_questions/match_official_frames.py`
  - `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py`
- Areas touched: `packages/llm`
- Commits: `495d4cb02 fix(policy-questions): close read DB connection before embedding (#6067)`
- Range reviewed: `13d69b5716b32eead017b4289c8d0f396887c096..495d4cb027c12ac57bdab5296995c68c54924212`

## Direct Answers to Review Checks
1. **Read connection closed before `match_turns_to_reasons()` even on exceptions:** Yes (`try ... finally: read_conn.close()`).
2. **Write connection skipped on `--dry-run`, opened after embedding, closed on exceptions:** Yes (`if args.dry_run: return 0` precedes `write_conn = db.connect(...)` wrapped in `try ... finally: write_conn.close()`).
3. **Fresh-connection issues in `write_matches()` / `db.connect()` / `db.upsert()`:** None. `load_from_db()` sets no session state; `write_matches()` commits `CREATE_SQL` and `db.upsert()` commits `execute_values`.
4. **Privacy, neutrality, content-safety, contract, style regressions:** None.
5. **Unit test coverage:** Covers happy path connection order, `read_conn.closed is True` before `match_turns_to_reasons()`, separate write connection, and `--dry-run`.

## Scans
- Secrets: clean
- Fabricated data: clean (synthetic fixtures only inside `tests/`)
- Personal data / Privacy & data ethics: clean
- Nonprofit and neutral: clean
- Content safety: clean
- Destructive / bulky data changes: clean

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py:190-246` — Exception paths (`load_from_db` / `write_matches` raising) are not explicitly asserted; both `finally` blocks are visibly correct.
- `packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py:206` — `fake_connect(_url)` does not assert `--database-url` forwarding to both connections.

## Verification
- `PYTHONPATH=/home/developer/projects/on-6067/packages/llm/src pytest packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py tests/test_brand_name.py -q` — 15 passed.
- `ruff check packages/llm/src/llm/policy_questions/match_official_frames.py packages/llm/src/llm/policy_questions/tests/test_match_official_frames.py` — clean.
- Required GitHub CI checks verified green before merge.

## Verdict
`approve-with-nits` — safe to merge once required GitHub CI checks are green.
