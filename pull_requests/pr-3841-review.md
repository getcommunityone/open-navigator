---
pr: 3841
issue: 3390
verdict: approve
---

# PR #3841 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3390-speaker-capacity`, `Refs #3390` (first slice); the issue has all four parts and the Attributes table, repeated in the PR.
- **Placement:** new code is a library module in `packages/llm` with a `python -m` entry point; nothing added to `scripts/`.
- **Scans:** no secrets, no paid calls, no fabricated data, no data or dbt changes.
- **Privacy (AGENTS.md):** only first-person statements in `public` turns count; nothing is inferred. No verbatim text is written. Sensitive statements (clergy, patient, disability, immigration) collapse to `other` with no detail and are dropped beside a real capacity; "disabled veteran" yields `veteran` only. `parent` keeps nothing about a child. Organisation names are kept only for groups a speaker says they speak for (public, per the issue).
- **Correctness:**
  - `_GROUP_RE` keeps the name case-sensitive (scoped `(?i:)` on the lead phrase only), so "member of the public" and "on behalf of myself" give no group; tests cover both.
  - Applicant/developer phrases are not double-counted as a group.
  - Rows are keyed by speaker, capacity and group name, first evidence turn kept.
- **Verification:** 26 passed, 1 skipped in `packages/llm/src/llm/mentions/tests`; ruff clean.
- **Docs:** `meeting-mentions.md` gains the capacity rules and the dated decision.

## Nits
- Chair call-outs are a later slice; the regexes will want tuning on real transcripts when the loader runs.

No blocking findings.
