---
pr: 5650
branch: fix/5615-topic-one-reading
title: "fix(api): a topic's public side, meeting count and votes come from one reading"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: ae925f96a3fae0625706d771571494b8df7bd274
verdict: approve-with-nits
---

# PR 5650 review

## Summary
Every topic screen now takes the public's side, the number of meetings and the votes from one place each. Fewer meetings show a
vote than before, on purpose: the old count passed on every AI reading, however unsure.

## Scope of Change
- New `api/topic_actions.py`: one rule for what a council or board did, used by What happened, Votes, the timeline, the decisions
  list and What was said.
- `api/topic_readings.py`, `topics.py` and six other topic routes: the public's side from `proposition_meeting_reading`, for the
  topic's own meetings, two recordings of one meeting counted once.
- `GET /api/topics/{topic}/meetings`: gains `read_total`; the page and its counts come from one query instead of two.
- Web: the chart on What was said puts each meeting in one group. No new route, table or model.

## CI Status
Backend Tests failed on `b3edd8cb6`: three tests in `tests/test_api_topics.py` used a stand-in database that knew the people query by
its old first words. Fixed, and the "a failure is not zero meetings" test now covers the new single read too. A full pass is needed on
the last commit before merging.

## Findings
🔴 Blocking: none.

🟡 Should fix (fixed here):
- The chart on What was said read "16,133 meetings read" for a topic with 14,930, because "in passing" meetings were added on top of
  the read ones they belong to. It now reads "1,674 of 14,930 meetings read; the public took a side in 185", with a test.
- What was said took longer than on main at first, because the counts and the page each read every meeting. Now one read.

🔵 Nits:
- Some real votes go missing: in a sample of 16 actions the newer reading overruled, 2 or 3 could be real. Written in the doc.
- Pickleball still counts some finished courts as moved forward. The topic isn't shown yet; #5602 checks it again first.
- `fetchrow_tier_aware` in `api/attribution_tier.py` has no caller left but its test.

## Neutrality and privacy
- A candidate forum, election coverage or an interview never shows an outcome, so a candidate's name never stands beside a vote.
- Both sides are counted by the same rule, and the words are for and against only.
- No new personal data. Suppressed speakers, possible minors and school boards stay filtered in the query, with tests.

## Verification
- `pytest` on every file that touches these routes: 964 passed, 25 skipped (they need a test database, which CI has). `npx tsc --noEmit`: clean. `vitest` on the changed files:
  passed.
- Read-only check of 8 topics nationally and in AL, GA, CA and TX: the screens agree in all 40 on where the public spoke, the votes
  and the meetings (data centers have no Votes screen).
- 96 requests compared before and after the query change: all identical.
- Topic screens opened at 1440 and 390 wide: no page errors, no failed requests, no sideways scroll.
