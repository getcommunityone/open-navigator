---
pr: 5414
branch: fix/5413-xml-and-download-hardening
title: "fix(ingestion,accessibility): guard XML parsing, bound S3 paging, and clean up .part files"
author: BlueHopper6
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 906e8e256
verdict: approve
---

# PR Review: safer downloads and XML reading

## Summary

A failed download no longer leaves a half-written file behind, a list that repeats its page marker stops with an error instead of running
forever, and XML with entity declarations is refused.

## Scope of Change

`packages/ingestion/src/ingestion/givingtuesday/download.py`, `packages/accessibility/src/accessibility/verapdf_cli.py`, and tests.

## CI Status

GitHub's checks passed on the branch joined with `main`, except `Trusted author`, which can't see a private organization membership and
waits for the owner's label. They run again on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None. Checked: the downloader never resumed from a half-written file, so deleting it loses nothing. The page limit is 100,000 files; the
list it reads fits in one page today.

### 🔵 Nit (Minor)

- A PDF report over 10 MB now reads as "no result", the same as a broken one, with no line in the log.

## Neutrality, privacy and content safety

No text shown to readers changes. No personal data is added.

## Verification

- 9 tests passed. They use a stand-in server, so nothing was downloaded.
- The whole change was read line by line.

## Approval

The author is a member of the organization. The owner said on 29 December 2026 that the author is known, and asked for this pull request to be
reviewed, approved and merged.
