---
pr: 3572
branch: fix/3561-one-open-navigator-user-agent
title: "fix(scrapers): one open-navigator User-Agent for every fetcher, and the survey's home-line retry for a 403"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: github-actions
head_sha: 046d3348e88eaea10dd39029555509f46ea7c804
verdict: approve-with-nits
---

# PR Review: fix(scrapers): one open-navigator User-Agent for every fetcher, and the survey's home-line retry for a 403

## Summary

Automated review (#648) for PR #3572 on `fix/3561-one-open-navigator-user-agent`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `packages/core-lib/src/core_lib/http/__init__.py`
- `packages/core-lib/src/core_lib/http/client.py`
- `packages/core-lib/src/core_lib/http/user_agent.py`
- `packages/ingestion/src/ingestion/bls/qcew.py`
- `packages/ingestion/src/ingestion/cdc/places.py`
- `packages/ingestion/src/ingestion/census/government_units.py`
- `packages/ingestion/src/ingestion/census/household_pulse.py`
- `packages/ingestion/src/ingestion/census/load_aspep.py`
- `packages/ingestion/src/ingestion/conferences/cocalliance.py`
- `packages/ingestion/src/ingestion/data_centers/application_links.py`
- `packages/ingestion/src/ingestion/data_centers/community_events.py`
- `packages/ingestion/src/ingestion/deflock/cameras.py`
- `packages/ingestion/src/ingestion/dot/download.py`
- `packages/ingestion/src/ingestion/fec/bulk.py`
- `packages/ingestion/src/ingestion/geocode/census_batch.py`
- `packages/ingestion/src/ingestion/givingtuesday/download.py`
- `packages/ingestion/src/ingestion/hud/load_cdbg.py`
- `packages/ingestion/src/ingestion/jurisdiction_urls/check.py`
- `packages/ingestion/src/ingestion/localview/dataverse.py`
- `packages/ingestion/src/ingestion/localview/download.py`
- `packages/ingestion/src/ingestion/municipal_generic.py`
- `packages/ingestion/src/ingestion/nccs/download.py`
- `packages/ingestion/src/ingestion/news/__init__.py`
- `packages/ingestion/src/ingestion/openpublica/client.py`
- `packages/ingestion/src/ingestion/openstates/bill_documents.py`
- `packages/ingestion/src/ingestion/openstates/download.py`
- `packages/ingestion/src/ingestion/opioid_settlement/michigan.py`
- `packages/ingestion/src/ingestion/opportunity_atlas/download.py`
- `packages/ingestion/src/ingestion/org_events/fetch.py`
- `packages/ingestion/src/ingestion/osf/download.py`
- `packages/ingestion/src/ingestion/shelters/directory.py`
- `packages/ingestion/src/ingestion/usagov/directories.py`
- `packages/ingestion/src/ingestion/usaspending/client.py`
- `packages/ingestion/src/ingestion/wikicommons/download.py`
- `packages/ingestion/src/ingestion/wikimedia/download.py`
- `packages/scrapers/src/scrapers/al_sos/lookup.py`
- `packages/scrapers/src/scrapers/ballotpedia/ballotpedia_integration.py`
- `packages/scrapers/src/scrapers/civicsearch/client.py`
- `packages/scrapers/src/scrapers/discovery/http_fetch.py`
- `packages/scrapers/src/scrapers/discovery/scrape_http.py`
- …and 31 more

## CI Status

See the PR checks on `046d3348e88e`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve-with-nits**
