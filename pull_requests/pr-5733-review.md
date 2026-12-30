---
pr: 5733
branch: feat/5714-meeting-agendas-and-minutes
title: "feat(meetings): every meeting page shows its agenda and minutes, and they open on our page (#5714)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: github-actions
head_sha: eea39bd2fd318644766731457ef07b44cb7cb163
verdict: approve-with-nits
---

# PR Review: feat(meetings): every meeting page shows its agenda and minutes, and they open on our page (#5714)

## Summary

Automated review (#648) for PR #5733 on `feat/5714-meeting-agendas-and-minutes`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/documents.py`
- `api/routes/jurisdiction_meeting_documents.py`
- `api/routes/meeting_official_documents.py`
- `dbt_project/contracts/meeting_official_document.odcs.yaml`
- `dbt_project/contracts/products/open-navigator-public-api.odps.yaml`
- `dbt_project/macros/meeting_name_words.sql`
- `dbt_project/macros/publish_public_serving.sql`
- `dbt_project/models/marts/_schema_meeting_official_document.yml`
- `dbt_project/models/marts/meeting_official_document.sql`
- `packages/hosting/src/hosting/topic_nightly.py`
- `tests/db/test_meeting_documents_geoid_collision_400.py`
- `tests/test_jurisdiction_meeting_documents.py`
- `tests/test_meeting_official_documents_5714.py`
- `web_app/pdfCmaps.test.ts`
- `web_app/pdfCmaps.ts`
- `web_app/src/api/meetingDocuments.test.ts`
- `web_app/src/api/meetingDocuments.ts`
- `web_app/src/components/DocumentViewer.test.tsx`
- `web_app/src/components/DocumentViewer.tsx`
- `web_app/src/components/DocumentViewerContext.test.tsx`
- `web_app/src/components/DocumentViewerContext.tsx`
- `web_app/src/components/record/OfficialDocuments.test.tsx`
- `web_app/src/components/record/OfficialDocuments.tsx`
- `web_app/src/lib/api.types.ts`
- `web_app/src/pages/MeetingByVideo.test.tsx`
- `web_app/src/pages/MeetingByVideo.tsx`
- `web_app/src/pages/MeetingDetail.test.tsx`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/OpenPublicaMeeting.test.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_app/src/pages/TownDocuments.test.tsx`
- `web_app/src/pages/town/TownSections.tsx`
- `web_app/src/pages/town/town.test.tsx`
- `web_app/src/utils/documentViewer.test.ts`
- `web_app/src/utils/documentViewer.ts`
- `web_app/src/utils/officialDocuments.test.ts`
- `web_app/src/utils/officialDocuments.ts`
- `web_app/tsconfig.node.json`
- …and 2 more

## CI Status

See the PR checks on `eea39bd2fd31`.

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
