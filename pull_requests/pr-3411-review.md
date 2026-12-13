---
pr: 3411
issue: 3410
verdict: request-changes
---

# PR #3411 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3410-openpublica-turns`, `Closes #3410`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no changes to served paths or the warehouse. Privacy: residents are shortened to "First L." in the turn file, the Haiku prompt forbids inferring personal traits and sees only turn text and names the transcript already holds, and the role call answers `unknown` unless a member of the public is shown speaking. Bronze is read-only.
- **Correctness:**
  - The new path is opt-in (`--transcripts-from openpublica`; the default is `gemini`), so the existing batch is unchanged. A meeting without speaker segments is left out unless `--allow-gemini`.
  - Haiku's cost is held on disk as a `-pending.json` with `paid_usd`, so the cap counts it; its output cap is 3,000 tokens because adaptive thinking is billed inside it (600 returned an empty answer, found in the first test run).
  - The report's `prompt_version` is `pass2-v1+openpublica`, so it loads as its own row.
- **Verification:** 76 unit tests in the filtered run pass; ruff is clean. The known-answer test (3 meetings, the only OpenPublica meetings with both a Gemini read and speaker segments) misses the stated pass mark once: Madison's official+staff share is 0.91 against Gemini's 0.79 (12 points, mark is 10), in both runs. The other two meetings pass, and the public share is never above Gemini's. Two runs gave the same role mix (the rules decide most speakers) and different resident sides on Tuscaloosa 10-19 (2 and 5 against Gemini's 3).
- **Blocking:** the pass mark is not met on one of three meetings. Fix or restate the tolerance with the owner before a full Alabama batch. The cause is speakers addressed by title who are public speakers (about 7 of 29 speakers on Madison); a tighter address rule or a Haiku check on short-turn speakers addressed by title would address it.
- **Docs:** `meeting-reading-tables.md` is updated.

## Nits

- Tuscaloosa 10-20 gives 4 to 6 items against Gemini's 12: OpenPublica's transcript has 78% of Gemini's characters, so the loss is in the transcript, not the merge (the 90 s / 1,200 character turn cap changed 54 turns to 56).
- Only 3 meetings could be tested; more known-answer meetings need more Gemini reads.
