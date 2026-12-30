---
pr: 5613
branch: fix/5610-name-order
title: "fix(privacy): residents in a decision's record are shown as First L., whichever way their name was written (#5610)"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 7ed2025cc5512f4458c66e606edf5fb16acf51a9
verdict: approve-with-nits
---

# PR Review: residents in a decision's record are shown as First L.

## Summary
Speaker ids in a decision's record no longer carry a resident's full name to the browser. A name is turned round only when its
second word is a known first name; when unsure it is left out. A full name still in the text reads "[name]". Stories about health,
faith and the like, or about a child of any age, lose the id and the name. Officials, alders and selectmen included, keep theirs.

## Scope of Change
`api/decision_voices.py`, the `then` step of `redact_response`, decision, browse, lens and search routes, two `core_lib.privacy`
modules, `web_app/src/lib/speakers.ts`, tests and `web_docs/docs/development/privacy-and-data-ethics.md`.

## CI Status
See the pull request's checks. It merges only when they are green.

## Findings
### 🔴 Blocking
None left. An independent reviewer found adults called students, officials shortened and a town's name replaced in the first
version. The text rule was cut back to whole names only, with tests.

### 🟡 Should fix
None.

### 🔵 Nits
- About 1.9% of names written last name first can still show a last name in the shortened id (held-out test).
- Accented names and names with an unlisted middle word aren't matched in text.
- Cards, maps and lists don't carry the ids, so they show what the site's filter leaves, as on main.

## Neutrality and privacy
Tests use made-up names. Leak scan of 3,000 decisions: 3,402 private ids, no resident's raw id served.

## Verification
995 privacy and decision tests passed on the merged code. Wider set: 754 passed; one 5-second time limit failed on a busy machine
and passed alone. Web: 64 passed. CPU per decision, p99: 45 ms on main, 42 ms here.
