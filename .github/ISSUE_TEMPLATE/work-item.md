---
name: Work item
about: A change to make (feature, fix, chore or docs). Fill in all four parts before the first commit.
title: "<type>(<scope>): <what changes>"
labels: ""
---

Story: <story key>

<!-- Every issue names the Jira story it serves, for example `Story: READ-3.1` (project SCRUM; keys are on the
Stories tab of the plan workbook).
After opening the issue, run `python ~/projects/agile-navigator/scripts/tracker_sync.py attach --apply`: it files the
issue as a subtask of that story and adds a Jira line below. No story fits? Delete the Story line and say why; the
issue goes to the quarter's triage story. -->

| Attribute | Value |
|---|---|
| Epic | <epic key, for example READ> |
| User story | <story key> · <story title> |
| PI · Sprint | <quarter> · <sprint> |
| Points | <points> |

## Problem

<!-- What is wrong or missing, and who it affects. Link the evidence: a failing test, a log line, a screenshot, a
user's feedback issue. -->

## Done when

<!-- One line per check a test or reviewer will make, for example:
- `GET /api/jurisdictions?state=AL` returns `state_code` and `state` for every row -->

## Contract

<!-- Every name the work adds or changes that a test or another layer will use:
- API: path, parameters, response fields and their types.
- Data: the dbt model or table, its grain (one row per what), its typed columns, its primary key and foreign keys.
- UI: the route and the URL parameters it reads (?state=&city=). -->

## Read first

<!-- The files to change and the rules that govern them (sections of CLAUDE.md / AGENTS.md, docs under
web_docs/docs/). -->
