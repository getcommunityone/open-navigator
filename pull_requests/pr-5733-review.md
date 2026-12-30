---
pr: 5733
issue: 5714
branch: feat/5714-meeting-agendas-and-minutes
title: "feat(meetings): every meeting page shows its agenda and minutes, and they open on our page (#5714)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude
head_sha: eea39bd2fd318644766731457ef07b44cb7cb163
verdict: approve-with-nits
---

# PR Review: agenda and minutes on every meeting page (#5714)

## Summary

A new table, `meeting_official_document`, decides which agenda or minutes file belongs to which recording. All three meeting
pages show those files as buttons near the top, and a PDF opens on our page. A town's page lists its newest files under the
board's own name.

## Scope of Change

- dbt: `meeting_official_document`, macro `meeting_name_words`, its contract, the nightly list.
- API: `GET /api/meeting-documents`, `limit` and the board's name on `GET /api/jurisdiction/{id}/meeting-documents`, the file opener's list of allowed addresses.
- Web: `OfficialDocuments`, `DocumentViewer` (whole file, zoom, full screen on a phone), the three meeting pages, the town page.
- Docs: `meeting-official-documents.md`.

## Findings

Two independent reviews. The second read only what changed after the first.

### 🔴 Blocking

None left. The second review found one, now fixed:

- About 34 recordings of other boards filed under the council ("Boston School Committee", "Evansville Police Pension Board", "Saint Paul HRA Board") took the City Council's files. The rule now reads the word before "board", "commission", "authority" or "agency". Tried on the built table, it stops those 34 and keeps all 7 where the commission is the council ("Miramar Commission"). In the model's unit test.

### 🟡 Worth fixing

Both fixed:

- A work session's agenda was still given to the regular meeting when it was the only file that day (35 recordings). Now neither way round is allowed, unless the file is of both. In the unit test.
- The town list's filter for unsafe titles had no test. It has one now.

### 🔵 Nits

- A generic title joins unrelated boards on the town list: Harwich's "One Time Event" puts council and historic files of a day in one group. The files are right, the heading is vague.
- A few files are pictures of pages: they open, but can't be searched (3 of 72 opened with the viewer's code did not open at all).
- Most CivicPlus files show as "other files that day" until #5716's names reach this table (the read ends this evening).

## Neutrality, safety and privacy

Files are the governments' own public records, opened from their own address. Unsafe titles are left out of both lists, with tests. No person is tagged and nothing new is collected. The pictures show officials' and boards' names only.

## Verification

- Four blind samples, two reviewers each. The last, on files tied by this rule: 45 of 46 that could be read were right, and all 11 wrong pairs were refused. The two fixes from this review came after it and only take files away.
- The table is rebuilt with these fixes before the merge, and the result is in the pull request's description.
- Web, API and pipeline tests on the touched files, type check, and data contracts pass. A real agenda opened at computer and phone size.
