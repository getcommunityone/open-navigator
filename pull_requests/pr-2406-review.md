---
pr: 2406
issue: 2405
verdict: approve
---

# Review of PR #2406: fix(map): offer only the topic's own locations layer

Reviewed against `.claude/review-rubric.md`.

## Summary
`ownLayer` drops a `sites` or `cameras` request when the topic doesn't own that locations layer. `TopicCountyMap` tells `StoryCountyMap` which locations layer the topic owns. The switch options and the shared-link fallback both read the filtered layer, so a short-term rentals map never offers or shows data center locations.

## Findings
- 🟢 Correctness: the cameras topic still resolves through `cameraLayer`, data centers through `locationsLayer='sites'`, and other topics get `null`. 4 unit tests cover each case and the fallback note.
- 🟢 No fabricated data and no privacy surface; the change only narrows which layers are offered.
- 🟢 Docs: a dated line in `web_docs/docs/guides/data-stories.md`.
- 🟡 Nit: #2401 touches the same files (`StoryCountyMap`, `TopicCountyMap`, `mapLayer`). Whichever merges second needs a fresh merge from `main` and a test run.

## Checks
vitest stance and home: 378 tests pass. eslint and tsc are clean.
