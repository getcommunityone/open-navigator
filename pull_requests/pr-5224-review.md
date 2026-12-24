---
pr: 5224
branch: fix/4366-quoted-name-never-corrected
title: "fix(search): match a quoted name exactly, quickly, and never correct its spelling"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: claude-code
head_sha: fd9dafa135f634e722e4da3f6127694d6c1d0ecd
verdict: approve-with-nits
---

# PR Review: match a quoted name exactly, quickly, and never correct its spelling

## Summary

Quoted searches are never spell-corrected, and they check word order on the stored word vector instead of parsing each
transcript again. Reviewed by the session that wrote it, not an independent reviewer.

## Checked

- **Same answers.** `"delta dental"` is in 378 transcripts by either method (0.1 and 61 seconds). A database test compares
  lists and totals with the column, without it, and with one row missing it.
- **Other databases.** With no `content_tsv` column, or any transcript without it, the SQL is unchanged.
- **Unquoted searches.** The SQL is unchanged, and spelling correction still works for them (tests).
- **Injection.** The rewrite changes only fixed SQL text; the reader's words stay bound parameters.
- **Tests.** The 42 files that cover search pass. One fake connection was told there is no stored column.

## Nits

- The check that every transcript has the column runs once per API process, so a gap made later is seen after a restart. The
  dbt model fills the column for every row it writes.
- A database without the column can still time out on a common quoted name. The docs page says so.
