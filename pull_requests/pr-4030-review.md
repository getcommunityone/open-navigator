---
pr: 4030
branch: fix/4024-site-pin-details
title: "fix(map): a job center or shelter pin on the street map shows its details at the pin (#4024)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (the same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: fix(map): a job center or shelter pin on the street map shows its details at the pin (#4024)

## Summary

Opens a job center's or shelter's details at its pin instead of in a card off screen. Approve with nits.

## Scope of Change

- Areas touched: web_app (home map, street map), web_docs
- Range reviewed: `origin/main..063110484`

## CI Status

| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** none.
- **Fabricated data:** clean. A field the source leaves empty is left out.
- **Personal data:** none. These are organizations' public contact details, and domestic violence shelters are never in the points routes.
- **Destructive changes:** none.

## Strengths

- Source text is escaped, and a link that isn't a web address is dropped. Both are tested.
- Data centers keep their building popup.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The column's card, still shown on hover, prints the shelter source's short code.
- A long name can still run off the map's right edge. The popup shows it in full.
