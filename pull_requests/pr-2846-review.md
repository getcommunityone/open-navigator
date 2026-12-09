---
pr: 2846
issue: 2832
verdict: approve
---

# PR #2846 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/2832-info-icon-no-orphan`, `Closes #2832`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no personal data, no data changes.
- **Correctness:**
  - `HomeStoryTitle`: the ⓘ is placed exactly once, by whichever part ends the sentence. That is the place blank (`endsOnPlace`), the topic's last word (`endsOnTopic`, inside `.home-topic-last` but outside the `aria-hidden` text, so it stays reachable and clickable), or the last word of the trailing text (`glueInfo`). A test asserts the single `how-calculated`.
  - `SentenceHeading`: `lastDrawnIndex` folds a closing mark after a blank into that blank, matching how the render loop already draws it. With an empty template, `after` still renders (`lastDrawn < 0`).
  - The no-wrap span covers only the last word plus the ⓘ. `.how-calculated` resets to `white-space: normal`, so the panel text still wraps.
  - The screen-reader sentence (`sr-only`) is unchanged.
- **Verification:** a width sweep (140 to 680px) in Chrome on a home headline that ends on text and a story headline that ends on the topic: the ⓘ was never alone. 631 vitest tests pass, tsc and the build pass.
- **Docs:** a layout fix with no contract change, so no docs page is needed.

No blocking findings.
