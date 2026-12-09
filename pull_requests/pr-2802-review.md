---
pr: 2802
branch: fix/2763-dc-and-states-are-governments
title: "fix(dbt): the District of Columbia and the states count as governments"
author: jcbowyer
reviewed_at: 2026-12-09
reviewer: coordinator (Claude Code), against .claude/review-rubric.md
head_sha: see branch head
verdict: approve-with-nits
---

# PR Review: the District of Columbia and the states count as governments

## Summary

Refs #2763. States count as governments by type, and DC by a reviewed seed row. The new override seed feeds both the
governing-body model and `is_government`. DC gets a plain display name.

## Scans
- **Secrets, personal data, fabricated data:** none.
- **Destructive changes:** none. 53 rows flip `is_government` to true, and two Washington records gain a governing
  body.

## Findings

### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits (left, with reasons)
1. **Website coverage (#2577) now counts states and DC as governments.** That's correct, but the coverage share moves
   slightly.
2. **School districts (Census FUNCSTAT E) are still `is_government` false**, although they are special-purpose
   governments. It's out of scope here; changing it would move website coverage much more, so it needs the owner's
   call.
