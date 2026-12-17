---
pr: 4180
branch: fix/4179-publish-spelling-words
title: "fix(search): publish the word list that corrects misspelled searches"
issue: 4179
reviewed_at: 2026-12-16
head_sha: eb9ec1c547c89ef8e595a215d983128064ad9ef9
verdict: approve-with-nits
---

# Review of PR #4180

**Verdict: approve with nits.** The author session wrote this review; no second reviewer has read the change.

## Scans
- Secrets, fabricated data, destructive data changes: none found.
- Personal data: the list holds single words from public meeting transcripts with counts, and no link to a person or meeting. Words found in only one transcript are left out.

## 🔵 Nits
- The list includes misheard words from captions ("centerst"), so an odd suggestion is possible. A suggestion is used only when the typed words match nothing, and the page says which spelling it searched.
- Production gets the list at the owner's next publish. Without a trigram index there, the lookup reads all 294,801 words.

## Checks
- Typo, kept words and published list: covered by new tests.
