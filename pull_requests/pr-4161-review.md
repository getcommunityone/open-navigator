---
pr: 4161
branch: perf/4140-search-timeouts
title: "perf(search): answer in seconds, so meetings stop dropping out of results"
issue: 4140
reviewed_at: 2026-12-16
head_sha: b95df906a051128faeb5c17a79ab0c1c3b76c77a
verdict: approve-with-nits
---

# Review of PR #4161

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, personal data: none found. The public view serves the same kinds of text as before, from public agendas and minutes.
- Destructive data changes: none. The views are replaced and two indexes are added.

## 🔵 Nits
- Speed on the production copy isn't measured. It has no stored `content_tsv`, so ranking transcripts there still parses their text.
- Until the next build of `data_center_agenda_item`, three agendas it lists are served with their first 800 characters: their current text no longer mentions a data center.
- `gold.event_meeting_document_search_fts_idx` (39 MB), built while testing, is unused on the local warehouse. The next full build of the table drops it.
- The first full search after a restart can still cut off slow types (12 s measured). #4162 covers how the page shows that.

## Checks
- Meeting and transcript counts match the old queries for "walt maddox" and "data centers".
- 78 API, database and hosting tests and 7 web tests pass; CI is green.
