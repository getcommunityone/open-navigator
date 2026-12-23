---
pr: 5089
branch: perf/1495-caption-start-lookup
title: "perf(dbt): find where a topic comes up without testing every caption twice"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 42c3bc6e1f1ba589e7de42e460de714d768149a1
verdict: approve-with-nits
---

# PR Review: perf(dbt): find where a topic comes up without testing every caption twice

Reviewed by the session that wrote it; no second reader.

## Scans

Secrets, fabricated data, personal data, neutrality, destructive data changes: nothing found.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. The old and new lookups were run side by side on 864 links from 150 recordings: 0 start times differ. Captions with no start time sort last, so they are used only when the old version also gave no time.

### 🔵 Nit (Minor)

- 279 of the 864 sample links are in recordings without timed captions, so the comparison exercised the lookup on 585.
- No automated test guards the speed. The time limit does: a slow run fails and is reported.
- One recording with several topics still has its captions unpacked once per topic.

## Before merging

The step that failed tonight is rerun locally with this version; the result goes in a comment on the PR.

## Verdict

Approve with nits.
