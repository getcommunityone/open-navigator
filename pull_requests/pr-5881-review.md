---
pr: 5881
branch: feat/5880-web-archive-documents
title: "feat(meetings): agendas and minutes archive.org saved fill gaps on meeting pages (#5880)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: github-actions
head_sha: 7d3caa5a9bd8d4664017587aad9f45672c1156ff
verdict: approve
---

# PR Review: feat(meetings): agendas and minutes archive.org saved fill gaps on meeting pages (#5880)

## Summary

Automated review (#648) for PR #5881 on `feat/5880-web-archive-documents`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `CITATIONS.md`
- `api/routes/documents.py`
- `api/routes/jurisdiction_meeting_documents.py`
- `api/routes/meeting_official_documents.py`
- `dbt_project/contracts/event_meeting_document.odcs.yaml`
- `dbt_project/contracts/meeting_official_document.odcs.yaml`
- `dbt_project/macros/web_address_meeting.sql`
- `dbt_project/models/intermediate/_schema_web_archive_meeting_document.yml`
- `dbt_project/models/intermediate/int_web_archive_meeting_document.sql`
- `dbt_project/models/marts/_schema_event_meeting_document.yml`
- `dbt_project/models/marts/_schema_meeting_official_document.yml`
- `dbt_project/models/marts/event_meeting_document.sql`
- `dbt_project/models/marts/meeting_official_document.sql`
- `dbt_project/models/staging/_sources_internet_archive.yml`
- `dbt_project/seeds/jurisdiction_website_pair_denylist.csv`
- `packages/ingestion/src/ingestion/internet_archive/load_government_documents.py`
- `packages/ingestion/tests/test_internet_archive_load_government_documents_5880.py`
- `packages/scrapers/src/scrapers/net/public_dns.py`
- `packages/scrapers/tests/test_public_dns_5812.py`
- `pull_requests/assets/5880/agenda-open.png`
- `pull_requests/assets/5880/meeting-phone.png`
- `tests/test_document_proxy.py`
- `tests/test_jurisdiction_meeting_documents.py`
- `tests/test_meeting_official_documents_5714.py`
- `web_app/src/api/meetingDocuments.ts`
- `web_app/src/components/DocumentViewer.test.tsx`
- `web_app/src/components/DocumentViewer.tsx`
- `web_app/src/components/record/OfficialDocuments.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/TownDocuments.test.tsx`
- `web_app/src/utils/officialDocuments.test.ts`
- `web_app/src/utils/officialDocuments.ts`
- `web_docs/docs/development/internet-archive-community-media.md`
- `web_docs/docs/development/meeting-official-documents.md`
- `web_docs/docs/development/web-archive-government-documents.md`

## CI Status

See the PR checks on `7d3caa5a9bd8`.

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

**approve**
