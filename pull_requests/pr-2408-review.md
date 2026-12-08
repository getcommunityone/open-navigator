---
pr: 2408
issue: 2407
verdict: approve
---

# Review of PR #2408: fix(map): drilling into a state keeps the Comments layer

Reviewed against `.claude/review-rubric.md`.

## Summary
`resolveLayer` no longer swaps Comments for a locations layer when a state has no sides; it shows the towns with meetings and the existing fallback note. `LayerSwitch` marks Comments selected on that view and never disables it, so the switch always reflects the reader's choice.

## Findings
- 🟢 Correctness: `?layer=sites`/`cameras` still resolve as before (#2393 tests pass); only the implicit fallback changes. The national map always has sides, so it is unaffected.
- 🟢 No data shown that isn't real; the fallback note is the existing one.
- 🟡 Nit: AGENTS.md "UX: simple first" says that where the public didn't take sides, "the data-centers map shows data center locations". This PR follows the owner's newer instruction (stay on Comments). The rule text is the owner's to change, so it is left as is and flagged in the reply.
- 🟢 Docs: dated line in `web_docs/docs/guides/data-stories.md`.

## Checks
vitest 399 pass; tsc clean; eslint no new problems.
