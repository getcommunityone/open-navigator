---
pr: 3703
branch: fix/2166-part1-amount-format
title: "fix(llm): Part 1 prompt asks for amounts as plain dollar numbers"
author: claude (cloud worker 4)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: fix(llm): Part 1 prompt asks for amounts as plain dollar numbers

## Summary
The Part 1 prompt (now v3) states how to write `financial_items[].amount`: a plain dollar number with a point decimal
and no separators, or null. A new pure CLI, `llm.gemini.part1_amount_check`, counts saved amounts that break the rule
so the change can be checked on outputs already on disk. Tests cover the classifier, the file walk and the prompt
text. No model is called and no paid run starts. Approve with one nit.

## Scope of Change
- Files changed: 4 (+~200 / -2)
- Areas touched: prompts, packages (llm), web_docs
- Commits: 8a275ab69 fix(llm): Part 1 prompt asks for amounts as plain dollar numbers
- Range reviewed: `474608704..8a275ab69`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean. The example figures (`258559.25`) are format examples inside a prompt and tests, not served data.

## Strengths
- The prompt keeps "never estimate or add up figures"; null stays the answer when no single figure is said.
- `prompt_version` is a content hash, so the stored version moves with the wording without extra code.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/gemini/part1_amount_check.py`: "string" (a plain number sent as text) counts as not plain, so a
  run of old outputs reports many such rows. That matches the prompt ("a plain JSON number"), and dbt parses them
  fine; the summary line separates the reasons, so a reader can tell harmless strings from decimal commas.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/2166-…`, `Closes #2166` |
| Conventional Commits | Yes | |
| New Python in `packages/` | Yes | `python -m llm.gemini.part1_amount_check`, argparse `main()` |
| Logging | Yes | loguru |
| Context: version and test | Yes | prompt v3 + known-answer tests |
| Paid compute | Yes | none started |
| Docs | Yes | `context-engineering.md` |

## Test Coverage
Ran `pytest` on the new test file and `packages/llm/tests/test_part1_public_participation.py` (24 passed) and
`ruff check` on the new files. The check over real saved outputs needs the owner's `data/cache`; not run here.

## Verdict
approve-with-nits
