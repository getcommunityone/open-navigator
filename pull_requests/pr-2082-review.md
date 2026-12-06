---
pr: 2082
branch: fix/526-transcript-evidence-moves
title: "fix(youtube): settle 31 of the 46 wrong-town review rows from titles, transcripts and descriptions"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude (coordinator review of a seed-only diff); supersedes the automated #648 pass
verdict: approve-with-nits
---

# PR Review: settle wrong-town review rows from titles, transcripts and descriptions

## Summary
Seed-only. It appends to `youtube_channel_attribution_override.csv`:
- 12 channel-level moves;
- 2 channels unattributed (not government: hunting, Tea Party interviews);
- 238 per-video moves for regional channels.

Each row cites verbatim evidence: the title, the transcript-opening counts, or the description. It was applied
locally through the reviewed repair path, and the dry run afterwards is 0.

## Verification
- **Channel moves:** each channel was filed only under the wrong place, or it plus the target. Titles and
  transcripts agree (for example Yukon 282/285 titles; Fairfield County 7/8 transcripts plus SC).
- **Per-video moves:** only when the title names exactly one government that resolves to a single jurisdiction.
  School boards, candidate forums, and the South Burlington and North Versailles titles (which the place list
  misresolves) were left out. Sampled titles were checked by hand.
- **Before-values** are in `~/backups/rebuild_logs/{transcript_evidence_moves,regional_moves,review_round3}_before_*.csv`.

## Scans
Secrets: clean. Fabricated data: none; the evidence is verbatim. Personal data: only officials' public names, used
in research and not stored. Destructive changes: reattribution only, and it's reversible.

## Findings
### 🔵 Nits
- The YouTube loader's upsert still overwrites `jurisdiction_id` on every catalog crawl. Today's crawl undid about 450
  earlier fixes. bd's PR for #2083 adds a post-crawl repair step; the durable loader fix stays in #526.
- 6 review rows are deliberately left (owner agreed).

## Verdict
**approve-with-nits.**
