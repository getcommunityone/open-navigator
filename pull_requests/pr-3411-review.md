---
pr: 3411
issue: 3410
verdict: approve-with-nits
---

# PR #3411 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3410-openpublica-turns`, `Closes #3410`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no changes to served paths or the warehouse. Privacy: residents are shortened to "First L." in the turn file, the Haiku prompt forbids inferring personal traits and sees only turn text and names the transcript already holds, and the role call answers `unknown` unless a member of the public is shown speaking. Bronze is read-only.
- **Correctness:**
  - The new path is opt-in (`--transcripts-from openpublica`; the default is `gemini`), so the existing batch is unchanged. A meeting without speaker segments is left out unless `--allow-gemini`.
  - Haiku's cost is held on disk as a `-pending.json` with `paid_usd`, so the cap counts it; its output cap is 3,000 tokens because adaptive thinking is billed inside it (600 returned an empty answer, found in the first test run).
  - The report's `prompt_version` is `pass2-v1+openpublica`, so it loads as its own row.
- **Verification:** 85 unit tests in the filtered run pass; ruff is clean. The known-answer test on the 3 meetings that have both a Gemini read and speaker segments meets the pass mark on all three after the address rule was tightened (a title counts only with a name that matches the speaker's attributed name or a roster surname; a short speaker marked only that way goes to Haiku): official+staff 0.77 / 0.98 / 0.78 against Gemini's 0.79 / 1.00 / 0.80, public 0.12 / 0.02 / 0.08 against 0.19 / 0 / 0.19. Resident sides kept: 1 / 0 / 3 against 2 / 0 / 3.
- **Blocking:** none. The path is opt-in and the default is unchanged.
- **Docs:** `meeting-reading-tables.md` is updated.

## Nits

- Tuscaloosa 10-20 gives 4 to 6 items against Gemini's 12: OpenPublica's transcript has 78% of Gemini's characters, so the loss is in the transcript, not the merge (the 90 s / 1,200 character turn cap changed 54 turns to 56).
- Only 3 meetings could be tested, and the last run was a single run (the role mix was identical across two runs before the final rule change); more known-answer meetings need more Gemini reads.
- Madison keeps 1 resident side against Gemini's 2 (an official-side quote Gemini counted is not kept); Pass 2 keeps no false resident.
- The source-transcript gap (Tuscaloosa 10-20) is tracked in its own issue.
