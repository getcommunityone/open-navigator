---
pr: 3855
branch: feat/3250-obituary-photo-store
title: "feat(obituaries): clean uploaded photos and add the PhotoStore interface with a fake store"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(obituaries): clean uploaded photos and add the PhotoStore interface with a fake store

## Summary
First slice of #3250: photo cleaning (type, size, orientation, 1200 px, metadata stripped by re-encoding from pixels)
and the `PhotoStore` contract with an in-memory fake. No routes, tables or Drive calls yet; the new
`obituary-module.md` says what is built and what isn't. Works as tested. Verdict: approve.

## Scope of Change
-  5 files changed, 392 insertions(+)
- Areas touched: packages (core-lib), web_docs
- Commits: 6a843841 feat(obituaries): clean uploaded photos and add the PhotoStore interface with a fake store
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (the doc names the shared drive and says a service account manages it, no keys).
- Fabricated data in a served path: none. Personal data: none; the change removes GPS/EXIF from photos.
- Destructive data changes: none; `archive` moves, never deletes.

## Strengths
- Metadata stripping is verified against a fixture that really carries GPS EXIF.
- Content-type/contents mismatch and decompression bombs are refused.
- `drive` setting fails loudly instead of falling back to the fake store.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `clean.py`: the 5 MB limit is checked after the bytes are in memory; the upload route should also cap the request
  body size so a huge upload is cut off early.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #3250 |
| New Python in packages/ | Yes | core-lib |
| Privacy (no EXIF/GPS) | Yes | tested |
| Docs with the change | Yes | `obituary-module.md` (new, kebab-case, frontmatter) |

## Test Coverage
`test_obituary_photos.py`: 15 passed locally (resize per format, no enlarge, EXIF/GPS strip and orientation,
transparency, rejections, filename safety, fake store, setting).

## Verdict
approve.
