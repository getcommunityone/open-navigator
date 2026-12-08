# PR #2452 review: sticky map Back bar

verdict: approve

Closes #2451. Rubric: `.claude/review-rubric.md`.

- CSS sticky within the map wrapper, using the existing `--site-header-h`. The `data-sticky-bar` attribute is only set when drilled, so national view is unchanged.
- z-index 30 is below the header (50). A white background keeps it off the map's text.
- No data change. Docs: a dated line is added. HomeStoryMap tests check for `data-bar` content only; the class name doesn't affect them.
