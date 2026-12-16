---
pr: 3975
branch: docs/3974-spend-ask-shows-budget
title: "docs(agents): every request to spend states the monthly budget and month-to-date spend"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: Claude Code (the session that wrote the change)
head_sha: 5879a5482
verdict: approve
---

# PR Review: every request to spend states the monthly budget and month-to-date spend

## Summary
Closes #3974. Records an owner rule in `AGENTS.md` ("GPU and paid compute") and points to it from the LLM spending
budget page. Text only.

## Findings
- 🔴 None.
- 🟡 None.
- 🔵 None.

## Checked
- `python -m llm.usage.report --month` exists and prints spend and limit per model and in total, as the rule says.
- The link from `AGENTS.md` to `web_docs/docs/development/llm-spending-budget.md` resolves.
- The rule adds to the GPU rule beside it and contradicts nothing in `AGENTS.md` or `CLAUDE.md`.

## Scans
- Secrets, personal data, fabricated data, destructive changes: none. No spend figures are in the diff.

## Tests
- Docs only, so no unit tests. The documentation build runs in CI and wasn't run locally.
- No separate reviewer read this: it is 16 added lines of text recording the owner's own request.
