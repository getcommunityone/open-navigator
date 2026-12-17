---
pr: 4286
branch: feat/4216-near-my-home
title: "feat(web_app): see what is within a mile of a home address"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude (agent, same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: what is near my home

## Summary

`POST /api/near-home` takes a home address or ZIP in its body and returns what we hold within a mile, and `/near-home`
shows it. First part of #4216: the block-group table and "Follow my neighborhood" stay open.

## What was checked

- **The address is kept nowhere.** A test runs the real Census call against a stand-in with every log level on and one
  table failing with the address in its error text: no log line or span holds the address, ZIP, point or block group. In
  a browser, no request URL and no local or session storage held it. The local API's log had none after several look-ups.
- **httpx was the leak to close.** At INFO it writes the whole Census URL. `governing_body.py` now sets it to WARNING.
- **Masking.** Found while checking: the first version showed a decision's street address that the decision's own page
  masks. Headlines now go through `redact_text` with the place's officials; a test covers an address and a name.
- **Private shelters** are excluded in SQL in both scopes, and a test fails without it.
- **Real data only.** Every row comes from a served table. A kind that can't be read is listed as unavailable, not zero.
- **Points.** Feed America places many rows at a ZIP code's center and lists care agencies as food pantries (#4281).
  Only its rows with a page of their own are used. Of those 42,063, 113 share a point with a different street number.
- **Live run:** Tuscaloosa City Hall, a public building in Reading, MA, ZIP 35401, an unknown ZIP and a made-up address.
- **Widths** 320, 390, 768 and 1280: no sideways scroll. The missing side margin on phones was found here and fixed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in this change. #4281 (hospices listed as food pantries on town pages) is older and has its own issue.

### 🔵 Nit (Minor)

- Distances are straight lines, not walking or driving distance. "Within a mile" is true, but a river can make it longer.
- `[address]` in a headline reads oddly on a page about addresses. It matches the rest of the site.
- Located decisions exist mainly in Massachusetts, Alabama and Georgia, so many addresses will show none. The page says
  "on record".

## Verdict

**approve-with-nits**
