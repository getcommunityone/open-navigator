---
pr: 3348
branch: fix/3347-jobs-incentive-keywords
title: "fix(topics): link incentive-deal meetings to Jobs and workforce (#3347)"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: link incentive-deal meetings to Jobs and workforce (#3347)

## Summary
The PR adds 14 incentive-deal phrases to topic 100145's keywords in `seeds/curated_topics.csv`. The topic's link rule
stays at two distinct phrases (`curated_topic_link_rule`), so one passing mention of "tax incentive" can't link a
meeting alone. The decision, the measured effect and the phrases that were left out are written in
`topic-sentiment-diarization-plan.md`. The seed still parses: the row keeps its five columns, with the empty
`replaces_civicsearch_id` last.

## Scope of Change
- Files changed: 2 (a seed row and a docs paragraph)
- Areas touched: dbt seeds, web_docs
- Range reviewed: `origin/main...HEAD` (head 46af0b80d)

## Scans
- Secrets: none.
- Fabricated data in a served path: none. The docs figures are dated measurements on the local warehouse.
- Personal data and privacy: none. Keywords only. The sample quotes stay out of the repo.
- Destructive data changes: none. A seed row grows. The link rebuild adds `topic_transcript_link` rows and drops none
  for other topics.

## Findings

### 🟡 Nits
- "Payment in lieu of taxes" also matches PILOT agreements for housing and utilities, which aren't jobs deals. It still
  needs a second jobs phrase to link, and the read decides whether a jobs question is on the table. Watch the hit rate
  after the first read.
- "Tax incentive(s)" can match a state-level incentive mentioned in passing. The same two-phrase guard applies.

## Verification
- I simulated the rule on the 12 Dec warehouse (`phraseto_tsquery`, two distinct phrases): Alabama 2026 goes from 88
  to 138 linked transcripts, and all 2026 from 4,926 to 6,849.
- In a 14-meeting Alabama sample, about half were incentive business.
- `dbt ls --select curated_topics+,+topic_place_reading` names the rebuild path after merge: `int_topic_phrase`,
  `int_topic_keyword_hash`, `int_transcript_keyword_topic`, `topic_transcript_link`, `topic_place_meeting` and
  `topic_place_reading`.
