---
pr: 3830
issue: 2457
verdict: approve
---

# PR #3830 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2457-mmq-side-chip`, `Refs #2457` (one slice of a larger issue); the issue has all four parts.
- **Scans:** no secrets, no fabricated data (the chip shows only the served `side`), no personal data, no data or dbt changes.
- **Correctness:**
  - The chip renders only inside the quote blockquote, after the speaker lead, and only when `side` is set; it reuses `POSITION_CHIP_LABEL` and `positionChipColors`, so wording and colours match the map card and the side key.
  - A card with no quote shows no chip, as before; the reason line already needs a quote's side and evidence.
  - The docstring change matches the code: only the `data_center_public_comment` path calls `speaker_stance_fields`.
- **Verification:** QuoteCard tests (49) pass with a new present/absent case; `tsc --noEmit` is clean.
- **Docs:** no contract change, so no docs page is needed.

No blocking findings.
