---
pr: 2920
issue: 2913
verdict: approve
---

# PR #2920 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2913-caps-speaker-label`, `Closes #2913`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no personal data, no data changes. Display only.
- **Correctness:**
  - `SPEAKER_LABEL` matches only mixed-case words (`[A-Z][a-z]…`) before a colon, so it can't remove all-caps text.
  - The detection floor stays at 8 caps letters, so short labels such as "Sarah Baxter: OK" stay as they are (tested).
  - In casing, a mixed-case token is returned untouched, so names in a caption keep their case. `:` and `>>` start a sentence, which matches how captions read.
  - Mixed-case prose with an emphasised word ("The Mayor said NO…") is still left alone (tested).
  - `<mark>` handling is unchanged.
- **Verification:** the existing #2589 cases still pass, and 2 new cases cover labels and detection. Over 27,947 real quotes, all 914 mostly-caps quotes are now caught and none in normal case is changed.
- **Docs:** no contract or behaviour change beyond the #2589 rule it repairs, so no docs page is needed.

No blocking findings.
