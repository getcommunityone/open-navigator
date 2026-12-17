---
pr: 4376
branch: feat/538-powerdms-reader
title: "feat(scrapers): read public meeting agendas and minutes from PowerDMS (#538)"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: python-packages-specialist subagent (read-only) and coordinator
head_sha: 3b17dfbb5
verdict: approve-with-nits
---

# PR Review: feat(scrapers): read public meeting agendas and minutes from PowerDMS (#538)

## Summary

Reads dated agendas and minutes from a government's public PowerDMS library, which the owner approved on 2026-12-17 (#4374 tracks written approval). Only papers with one date that say agenda or minutes get through. 151 platform tests pass offline.

## CI Status

Required checks are read on the final commit before merging.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. No served path changes what it shows about a person, and no data is deleted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important), all fixed in this PR

1. A meeting's id depended on the order of PowerDMS's list. Papers are now taken oldest first; the 500 rows already saved are unchanged.
2. A paper filed in two folders made two rows. It is now read once.
3. The check of whose library it is matched parts of words and ignored the state. It now needs whole words, the right state and the right kind of government.

### 🔵 Nit (Minor), left as they are

- Naming a registered library with --powerdms-site as well as --known-sources reads its list twice.
- No library is found by the survey until #4371 is merged and the survey has run again.

## Verdict

**approve-with-nits**
