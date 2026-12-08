# PR #2459 review: county meeting pager and speaker-first cards

verdict: approve-with-nits

Closes #2450. Rubric: `.claude/review-rubric.md`.

- **Privacy (blocking check, passes):** speaker names go through `speaker_fields()`, so non-officials are "First L." and low-confidence attributions are dropped. No sensitive traits.
- **No fabricated data:** the counts are the API's total and the published county readings. A missing speaker says so. The thumbnail only shows with a real YouTube id.
- **Match evidence (web_app/CLAUDE.md):** the verbatim passage is shown with `<mark>` highlights via `highlightSnippet`.
- **API:** additive fields only. pytest covers resident, official, none and missing table.
- **Docs:** a dated line is added.
- **Nits:** existing react-refresh warnings. The card can run taller than the viewport on short screens, where the hint sits below the fold. The meeting link reloads the page (plain <a>).
