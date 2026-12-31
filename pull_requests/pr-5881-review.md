---
pr: 5881
issue: 5880
branch: feat/5880-web-archive-documents
title: "feat(meetings): agendas and minutes archive.org saved fill gaps on meeting pages (#5880)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 4c75db039dc62828b5f0e36b5dc5c2d763d1bb81
verdict: approve-with-nits
---

## What I checked

- A separate reviewer read the first version and asked for changes: nine findings, one blocking. All nine were fixed and the three models rebuilt.
  - **Blocking, fixed:** we listed a packet that Graham, North Carolina had taken down and replaced with a redacted copy. Only the redacted copy is listed now, checked again in the database after the rebuild. A unit test holds the rule.
  - Fixed: another town's files, blank placeholder agendas, misread dates, the same file shown twice, scraps of file names as board names, and files our viewer can't draw.
- Counts, by my own queries: 2,954 files on 2,287 recordings in 102 places. 2,281 of those recordings have no file from any other source.
- "Own file" matches: 40 of 40 right in a random sample from the final table.
- Opened on phone and desktop: a Brockton School Committee meeting and its agenda (the right board and day), a Montezuma County meeting with a file from the same day, and the documents lists of Fargo and Brockton. No sideways scrolling and no page errors.
- `models.odcs --check`: 256 contracts valid.

## 🔴 Blocking

None.

## 🟡 Should fix

None left.

## Nits

- A file that archive.org is slow to give took 14 seconds to open. The viewer waits up to 60.
- 13,597 of 19,154 files name no board, so they can only be listed as files from the same day.
- The two rows in the website denylist seed take effect at the next build that loads it. Los Altos Hills shows Los Altos's website until then.

## Privacy and safety

- Files about private people, students and arrests, and anything explicit, are left out by a rule with a unit test. The addresses stay whole in bronze.
- A government that withdraws a file without posting a redacted one can't be seen from the address. The docs say how a removal request is handled (`asked_to_remove`).
- Only public pages were read, one request at a time, named `open-navigator`.
