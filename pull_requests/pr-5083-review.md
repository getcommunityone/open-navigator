---
pr: 5083
branch: feat/4496-nickname-aliases
title: "feat(places): nicknames from Wikidata's also-known-as names, the most mentioned first"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: d66967260e43e6c0265ef401ef3480cdc904cbb5
verdict: approve-with-nits
---

# PR Review: feat(places): nicknames from Wikidata's also-known-as names, the most mentioned first

Each finding was checked against the code and the local warehouse.

## Scans

- Secrets: none.
- Fabricated data: none. Every name comes from Wikidata (CC0) and links to its item, and each count is a real phrase match in our transcripts.
- Personal data: none. These are place names only.
- Neutrality and content safety: names are shown as Wikidata gives them, and the existing `place_nickname_hidden` seed still removes a joke or an insult.
- Data change: bronze only gains two columns through `ADD COLUMN IF NOT EXISTS` with defaults, and nothing is deleted.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- Checked, no change: `place_nickname_mention` takes about 2.5 s a place. It isn't in the `nightly_safe` selector, so it rebuilds only after a Wikidata load, when someone names it.
- Checked, no change: the staging filter guards an empty place label. `position('' in x)` would be 1 and drop every alias, so the label goes through `nullif` and `coalesce(…, 0)`.
- Checked, no change: `recently_checked` runs the DDL before it reads `asked_aliases`, so a database that hasn't had the migration still works. The DDL was applied locally, and both columns exist.
- Checked, no change: `place_nickname`'s contract columns are the same, so the API and search need no change.

### 🔵 Nit (Minor)

- Transcripts are matched to places by state and name, not through `meeting_video_jurisdiction`. That table attaches only 3 Los Angeles transcripts, against 100 by name. The SQL header says why.
- Aliases appear only after the next Wikidata run, which waits while the query service answers 429.

## Verdict

approve-with-nits: no blocking finding. Merge when the required checks pass.
