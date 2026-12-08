---
pr: 2422
issue: 2421
verdict: approve
---

# Review of PR #2422: the Question menu keeps the reader's pick

Reviewed against `.claude/review-rubric.md`.

- 🟢 Correctness: with `topicId: 0`, the data-centers reading's queries are disabled, `defaultQ.isError` is false and `topicSlugs` is undefined, so it neither reads nor deletes `?proposition=`. While data centers is shown it behaves as before.
- 🟢 #2133 is kept: with the list known, a foreign slug is still dropped (tested).
- 🟡 Nit: the home-page cause is confirmed from the code, not in a browser (the live API lacks the story and the endpoint).
- 🟢 Docs line present; no fabricated data; no privacy surface.
