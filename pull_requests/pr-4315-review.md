---
pr: 4315
branch: chore/4300-brand-name-sweep
title: "chore(brand): say CommunityOne Navigator everywhere and guard against the old name"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: github-actions
head_sha: 7f0c6891e2a9b17ea5960f948d621bf74a57747a
verdict: approve-with-nits
---

# PR Review: chore(brand): say CommunityOne Navigator everywhere and guard against the old name

## Summary

Automated review (#648) for PR #4315 on `chore/4300-brand-name-sweep`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `.claude/commands/nightly-crawl.md`
- `.env.example`
- `.github/copilot-instructions.md`
- `.huggingface/README.md`
- `CITATIONS.md`
- `CLAUDE.md`
- `CONTRIBUTING.md`
- `Makefile`
- `README_HF.md`
- `__init__.py`
- `apps/open-navigator-web/README.md`
- `apps/open-navigator-web/app.yaml`
- `apps/open-navigator-web/build.sh`
- `apps/open-navigator-web/databricks.yml`
- `apps/open-navigator-web/requirements.txt`
- `apps/rag-chat-app/client/src/pages/AnalyticsPage.tsx`
- `apps/rag-chat-app/client/src/pages/Layout.tsx`
- `dbt_project/README.md`
- `dbt_project/contracts/alpr_camera.odcs.yaml`
- `dbt_project/contracts/alpr_local_group.odcs.yaml`
- `dbt_project/contracts/area_concern.odcs.yaml`
- `dbt_project/contracts/ballot_measure_data_center.odcs.yaml`
- `dbt_project/contracts/ballot_measure_result.odcs.yaml`
- `dbt_project/contracts/ballot_measure_topic_link.odcs.yaml`
- `dbt_project/contracts/bills.odcs.yaml`
- `dbt_project/contracts/body_membership.odcs.yaml`
- `dbt_project/contracts/body_recent_speaker.odcs.yaml`
- `dbt_project/contracts/browse_directory_summary.odcs.yaml`
- `dbt_project/contracts/browse_entity_place_transcript_count.odcs.yaml`
- `dbt_project/contracts/browse_entity_state_transcript_count.odcs.yaml`
- `dbt_project/contracts/browse_transcript_count.odcs.yaml`
- `dbt_project/contracts/business.odcs.yaml`
- `dbt_project/contracts/business_mention.odcs.yaml`
- `dbt_project/contracts/canonical_argument.odcs.yaml`
- `dbt_project/contracts/care_location.odcs.yaml`
- `dbt_project/contracts/cdbg_activity_summary.odcs.yaml`
- `dbt_project/contracts/cdbg_allocation.odcs.yaml`
- `dbt_project/contracts/civicsearch_topic.odcs.yaml`
- `dbt_project/contracts/company_grant.odcs.yaml`
- `dbt_project/contracts/conference.odcs.yaml`
- …and 264 more

## CI Status

See the PR checks on `7f0c6891e2a9`.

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
