---
pr: 5226
branch: feat/4366-quoted-name-moment
title: "feat(search): open a quoted name's result where the name is said"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude-code
head_sha: 46aa17eceabb46c7ad8d2c2b8640127b98fd06ed
verdict: approve-with-nits
---

# PR Review: open a quoted name's result where the name is said

## Summary

After a quoted search, the captions of the listed results are read once to find the name, and the link gets its second.
Reviewed by the session that wrote it, not an independent reviewer.

## Checked

- **Right moment.** The name must match whole words in order; the second is that of the caption it starts in (tests).
- **Never blocks a search.** One read by video id for the rows on the page. If it fails, the results open at the start.
- **Links.** The meeting, video and Open Publica pages all read `?t=`. The link stays on our own site.
- **Wording.** The count is of transcripts (`count_documents`), and the line now says so.
- **Privacy.** No new text or name is shown.
- **Tests.** 504 search tests and the zero-result page test pass.

## Nits

- Most LocalView and Open Publica transcripts have no times in the served table, so many results still open at the start.
- "Dentals" is matched by the search and here, but other word endings the search's stemming allows get no moment.
