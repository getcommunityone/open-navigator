---
pr: 2973
issue: 2965
verdict: approve
---

# PR #2973 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2965-info-public-not-it`, `Closes #2965`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no personal data, no data changes. Copy only.
- **Correctness:**
  - Every count is still said. Spoke and read share one sentence ("9 of 171"), so the silent count is implied. Not read yet keeps its total ("796 of 967"). Off-list labels and officials against the public stay as their own sentences.
  - No zero is stated as a count: with none spoken it says "didn't speak on X in any of N".
  - `cap` is a module-level helper. The function-local `cap` at line 719 shadows it only inside that function, so its behaviour there is unchanged.
  - `WHO.public.silent` is no longer used by the basis, and its text no longer says "it".
- **UX:** shorter, and the group is named in every sentence (AGENTS.md "plain words up front").
- **Verification:** caption tests were updated to the new sentences, with assertions against " it didn't" and "on it.". 1,941 tests pass; one load-induced timeout passes alone.

No blocking findings.
