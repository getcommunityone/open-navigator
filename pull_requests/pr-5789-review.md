---
pr: 5789
branch: feat/3052-read-official-pages
title: "feat(officials): read council members from government websites into contact_official (#3052)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: 89f10df08c7c
verdict: approve-with-nits
---

# PR Review: feat(officials): read council members from government websites into contact_official (#3052)

## Summary

Reads the members a government lists on its own council, commission or board page, by rules in code, and adds them to
`contact_official` where we hold nobody. Read in full by the agent that wrote it; no second reviewer.

## Scope of Change

- `scrapers/officials/roster.py` (the page rules), `crawl.py` (finding and reading the page), `read_pages.py` (the CLI).
- New `bronze.bronze_official_page_read`, `stg_official_page__council`, `int_official_page__council`, and a sixth leg of
  `contact_official` that fills gaps only.
- Tests, the ODCS contract and `web_docs/docs/development/official-directory-pages.md`.

## Rules checked

- **Privacy:** officials only. No phone is taken. An email is kept only when it carries the member's own last name and
  no other member shares it. Former members are left out.
- **No fabricated data:** a page with fewer than three members gives nothing. Places that share a name in a state are left
  out rather than guessed.
- **Scraping:** `PoliteClient`: robots.txt, one request a host, named as `open-navigator`, stops at 403, 429 or a bot check.
- **Keys and contracts:** primary keys and `not_null` tests declared; contract regenerated.

## Tests

- 111 tests passed. `dbt build` of the changed models: 51 passed, no warnings. Required checks are green.
- Real pages: 23 of 120 places picked at random gave members. 38 had a council page these rules can't read yet, 45 had none
  we could find, 14 failed or refused.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- A page of about one in three places has a layout the rules can't read. It gives nothing, never a wrong name.
- A mayor on a page of their own (Mountain Brook's is `/1193/Mayor`) is not read.

## Verdict

**approve-with-nits**
