---
pr: 2700
issue: 2699
verdict: approve-with-nits
---

# PR #2700 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2699-analysis-model-rank`, `Closes #2699`. The issue has all four parts.
- **Scans:** no secrets, fabricated data or personal data. **Destructive data change:** the new post-hook removes rows from six served marts on every build: lower-ranked models' rows for a meeting that has a better model's rows. The rows stay in bronze and can be rebuilt from it. Under `AGENTS.md`, this PR waits for the owner to say "merge", and the first trimming build is the owner's to run.
- **Correctness:**
  - The rank macro compares against a table-qualified column (a bare name bound to the seed's own column and broke the first build, which is fixed and commented).
  - The trim's `having count(distinct source_ai_model) > 1` plus `rank > best_rank` means a meeting with one model is never touched, and a meeting is never emptied.
  - The refresh only moves a meeting to a strictly better-ranked model and leaves `event_meeting_id` and `extracted_at` alone, so the #2691 ids and the watermark hold.
  - `-- depends_on: ref('analysis_model_rank')` puts the seed before the hooked models.
  - The preview counts match the PR table.
- **Docs:** `analysis-model-preference.md` rewritten, with the known gap stated.

## Nits (non-blocking)
- `analysis_model_rank_of` is a scalar subquery per row. That's fine at today's sizes (≤ 120k rows per mart), but a join would scale better.
- Two unlisted models tie at 1000 and both stay. Add a model to the seed when it comes into use.
- The known gap: a better analysis older than a child's watermark never brings its rows. The refresh can then show a better summary over lower-model children. This is documented.

No blocking findings. Waiting for the owner's "merge" because the change deletes served rows.
