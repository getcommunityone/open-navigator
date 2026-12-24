---
pr: 5232
branch: ci/1177-axe-in-ci
title: "ci(a11y): run the axe walk on every frontend PR, and name each story section (#1177)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (the author's own session)
head_sha: a28ba6dcd9fce185fc8dacb76ebd8968b62767a3
verdict: approve-with-nits
---

# PR 5232 review

## Blocking

None.

## Checked

- **The scan can fail.** A page that throws, or never shows a heading, fails. The first version answered calls with an empty 200, which crashed every page to blank.
- **It ran in CI**, on the runner's own Chrome, after the production build: four pages passed.
- **Mocked data stays in the test.** The two topic rows live in `a11y.e2e.ts` and never reach a served path.
- **Section names.** On the data center story with real data, all seven "Where do you stand?" sections are present and the landmark and heading rules find nothing.
- **Headings.** The unpublished, missing and failed story messages are the page's only heading in those states.

## Nits

- Full scans of the data center story with real data can pass the 90-second limit on a busy machine; the docs give the longer limit.
- Six minor `aria-allowed-role` findings on home stay; the issue asks for none at moderate or above.
- The Chrome version follows GitHub's runner image, so an image update could change results.
