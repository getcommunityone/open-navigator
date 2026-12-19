---
pr: 4711
branch: feat/2237-deflock-group-sites
title: "feat(deflock): read local anti-Flock groups' own websites for a description (#2237)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: overnight agent (self-review against the rubric)
head_sha: efe17fdba357a9ffa6546c4a0bc2a9fd1eacee72
verdict: approve-with-nits
---

# PR Review: feat(deflock): read local anti-Flock groups' own websites for a description (#2237)

## Summary
Adds `ingestion.deflock.group_sites`, a polite reader for groups whose listed link is a plain website, a bronze table, a staging view, the mart's `description` and a labelled line on the story panel. Verdict: **approve-with-nits**.

## Scans
- **Secrets:** clean.
- **Fabricated data:** clean. Nothing is filled in; a site that wasn't read or says nothing leaves `description` null.
- **Personal data / privacy:** clean. Emails and phone numbers are stripped before storing (tested); no organizer name is taken; only `link_kind = 'website'` is read, never social networks.
- **Scraping rules:** clean. Uses the shared `PoliteClient` (`open-navigator` agent, robots.txt and Crawl-delay, 2 s per host, host stops on 403/429 or a bot check). Tests cover robots disallow and the 403 stop.
- **Nonprofit and neutral:** clean. The text is the group's own, labelled "From the group's own site"; the panel already carries the one-sided note and the neutral line.
- **Destructive data changes:** none. The reader writes only its own new bronze table; no dbt build was run.

## Findings
No blocking or should-fix findings.

## Nits
- The first-paragraph fallback could carry a person's name if a site's opening paragraph names one; only emails and phones are stripped. Meta descriptions (tried first) rarely do. Revisit after the first real run.
- `group_key` has no database foreign key because `bronze_deflock_group`'s key is per batch; the staging view tests the relationship instead.
- The dated events list on the story is not built: events are stored, and no real events are on record yet.
- `dbt parse` could not run locally (dbt_packages not installed); CI checks it.

## Checks
pytest (9 new + 12 existing deflock tests) pass; vitest LocalGroupsPanel 2 pass; ruff clean. The ODCS contract was regenerated.
