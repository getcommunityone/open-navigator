---
pr: 4707
issue: 3110
verdict: approve-with-nits
---

# PR #4707 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `perf/3110-pass2-quote-check`, `Closes #3110`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no personal data, no data changes.
- **Correctness:** an ellipsis quote passes only when every piece is found in the same turn, in order, so an invented piece still fails; fillers and stutters are dropped from both sides. `same_speaker` still compares the speaker number, now without case. The cited turn still fixes the slice.
- **Verification:** 1423 llm tests pass; replay of 551 saved replies, no API calls.
- **Docs:** the Pass 2 cost-levers section of `topic-sentiment-diarization-plan.md` is updated.

## Nits
- "Done when" asks for under 1 in 10 on the original 60 replies; those can't be replayed under today's checks, so the PR reports the 551-reply figure (7.5%) instead.
- Most remaining Sonnet escalations are vote/summary checks, not quotes.

No blocking findings.
