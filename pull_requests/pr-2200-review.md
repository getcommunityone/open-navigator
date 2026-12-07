---
pr: 2200
branch: feat/2191-openpublica-site
title: "feat(api,web): serve and show Open Publica meetings, summaries and transcripts"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: github-actions
head_sha: 3b6669ea459d725d9ebe3904b318087749128be7
verdict: approve
---

# PR Review: feat(api,web): serve and show Open Publica meetings, summaries and transcripts

## Summary

Automated review (#648) for PR #2200 on `feat/2191-openpublica-site`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `api/main.py`
- `api/routes/meeting_browse.py`
- `api/routes/openpublica_meetings.py`
- `tests/test_api_openpublica_meetings.py`
- `web_app/src/App.tsx`
- `web_app/src/api/meetings.ts`
- `web_app/src/api/openpublica.ts`
- `web_app/src/components/MeetingCardList.tsx`
- `web_app/src/components/OpenPublicaMeetingsSection.tsx`
- `web_app/src/components/OpenPublicaPanel.tsx`
- `web_app/src/components/OpenPublicaSummary.tsx`
- `web_app/src/components/OpenPublicaTranscript.tsx`
- `web_app/src/lib/openpublicaFormat.ts`
- `web_app/src/pages/MeetingDetail.tsx`
- `web_app/src/pages/MeetingDocuments.tsx`
- `web_app/src/pages/OpenPublicaMeeting.tsx`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `3b6669ea459d`.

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
