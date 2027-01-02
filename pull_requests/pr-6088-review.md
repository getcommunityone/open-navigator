---
pr: 6088
branch: fix/6085-leader-question-argument-jname
title: "fix(dbt): select j.name as jurisdiction_name in leader_question_argument"
author: jcbowyer
reviewed_at: 2027-01-02
reviewer: research-subagent
head_sha: 4a1e42437
verdict: approve-with-nits
---

# PR Review: fix(dbt): select j.name as jurisdiction_name in leader_question_argument (#6085)

## Summary
1-line fix in `dbt_project/models/marts/leader_question_argument.sql:74` changing `j.jurisdiction_name,` to `j.name as jurisdiction_name,` so it matches `gold.jurisdictions.name` and existing marts conventions (`data_center_agenda_item`, `data_center_meeting_mention`, `recent_transcribed_meeting`, `segmented_meeting`).

## Scans
- Secrets: clean
- Fabricated data: clean
- Personal data / Privacy & data ethics: clean
- Nonprofit and neutral: clean
- Content safety: clean
- Destructive / bulky data changes: clean

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
None.

### 🔵 Nits
- `_schema_leader_question_argument.yml:56` describes `jurisdiction_name` as display name while `j.name` is the Census name; consistent with other marts models using `j.name as jurisdiction_name`.
- Pre-existing: exposes `state_code` without `state`.

## Verification
- `python -m models.odcs --check --dbt-dir /home/developer/projects/on-6085/dbt_project` — 262 contracts valid.
- `pytest tests/test_brand_name.py -q` — 9 passed.
- Output column and ODCS contract unchanged (`jurisdiction_name::text`).

## Verdict
`approve-with-nits` — safe to merge once required CI checks are green.
