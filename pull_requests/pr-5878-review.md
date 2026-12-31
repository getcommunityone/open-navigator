---
pr: 5878
issue: 5869
branch: fix/5869-street-crashes-by-place
title: "fix(traffic-safety): a town's deadly crashes are counted by where they happened"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 3f99c76230f074ba9da3a1ac827a6a40c35d1161
verdict: approve-with-nits
---

# PR 5878: a town's deadly crashes are counted by where they happened

## Summary
`GET /api/traffic-safety/streets` now counts the crashes inside a town's boundary, from the same column My block uses, so a town has one number.

## Scope of Change
- `api/routes/deadly_crash_points.py`: the query. Same path, parameters and fields.
- One sentence taken out of My block's info text, which said the two could differ.
- Docs: `deadly-crashes-layer.md`.

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits
- When two cities, or two New England towns, in a state have the same name, the written name is used, as before.
- A name shared by a city and a township means the city.

## Rules checked
- **Our numbers always match:** a test checks that both queries read the same columns; Tuscaloosa gives 60 in both.
- **Privacy:** unchanged. Month and year only, nothing about who was in a crash.
- **Docs with the change:** yes.
