---
pr: 4051
branch: feat/4050-str-license-caps
title: "feat(short-term-rentals): show license caps and the current rental count on the rules map"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: general-purpose subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: license caps and the current rental count on the rules map

## Summary
Puts Tuscaloosa's two license caps in typed columns, shown in the legend and popup, and shows the city's own count of
active short-term rentals with its date and source. The reviewer checked each reader-facing sentence against the
ordinance, the joins for repeated rows, and null and HTML handling. Four wording fixes were asked for and made.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. 429 is on the city's slide at 11:43 of the 2026-11-17 recording and was said aloud. No
  count against either cap was found, and the map says so.
- **Personal data:** clean.
- **Destructive or bulky changes:** none. Two columns were added to the local seed table by hand, because `dbt seed`
  doesn't add columns to a table that exists.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (all fixed in the branch)
1. "Of every kind" was our inference, not the city's words: removed.
2. The cap text left out "not student housing": added.
3. "In use now: we haven't found…" labelled a number we don't have: the label now shows only with a count.
4. The count line invited a comparison with the caps: it now says it isn't a count against a cap.

5. On a phone the Overview hid the count and pushed the colour key out of sight, because its notes "wait on the full map"
   and this layer has no fuller map. The count, key and notes now show there, and the column scrolls.

### 🔵 Nits (left)
- The legend says "150-license cap" without saying which homes it covers; the popup does.

## Checked on real data (2026-12-16)
- dbt build of the six models and seeds this change and its two follow-ups touch: 47 steps passed, 0 failed.
- Tuscaloosa's rules map in a browser at 1400 px and 390 px, on the follow-up branch #4073 with this branch's styles:
  429 with its date, both caps in the key, and each area's cap in its popup. No sideways overflow, no console errors.

## Verdict
Approve with nits.
