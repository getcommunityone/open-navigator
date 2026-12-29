---
pr: 5411
branch: fix/5410-enrich-gt990-hardening
title: "fix(scrapers): harden gt990 enricher async I/O, XML parsing, and UTC timestamps"
author: BlueHopper6
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 40628bf9c
verdict: approve
---

# PR Review: the tax filing reader is safer and doesn't block

## Summary

Reading a nonprofit's tax filing no longer blocks other work, always closes the download, refuses XML with entity declarations, and stamps times
in UTC. It also repairs "skip what is already enriched": a local `import datetime` inside the function hid the module's own.

## Scope of Change

`packages/scrapers/src/scrapers/irs/enrich_nonprofits_gt990.py` and its tests.

## CI Status

GitHub's checks passed on the branch joined with `main`, except `Trusted author`, which can't see a private organization membership and
waits for the owner's label. They run again on the commit that adds this file.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

One, fixed in this branch by the reviewer. The new size limit was 20 MB. Of 60,000 real filings listed from the public bucket, the median is
24 KB, but one is 38 MB: the largest grant-makers would have been recorded as unreadable. The limit is now 256 MB.

### 🔵 Nit (Minor)

- GitHub skips the tests that parse XML, because `xmltodict` isn't installed there. They were run here with it.
- Times stored before this change have no zone and are read as UTC, so a record can count as up to six hours older than it is. Harmless for a
  limit counted in days.

## Neutrality, privacy and content safety

No text shown to readers changes. No personal data is added.

## Verification

- 11 tests passed with `xmltodict` installed, the older tests of this file included.
- The whole change was read line by line.

## Approval

The author is a member of the organization. The owner said on 29 December 2026 that the author is known, and asked for this pull request to be
reviewed, approved and merged.
