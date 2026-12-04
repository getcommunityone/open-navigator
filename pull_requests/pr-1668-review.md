---
pr: 1668
branch: docs/1667-news-podcast-linking-design
title: "docs(web_docs): design for news and podcasts linked to topics, decisions, bills and officials"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: data-dbt-specialist subagent (read-only) and coordinator (Claude Code)
head_sha: 29b09280
verdict: approve-with-nits
---

# PR Review: docs(web_docs): design for news and podcasts linked to topics, decisions, bills and officials

## Summary

The PR adds one proposed design page and no code. The page describes a shared news and podcast pipeline and the
rule that links each item to a place, topic, company, state bill, public official, meeting and decision. A read-only
subagent checked the page's claims about existing code at `485bbe5f` and found no blocking problem, three important
ones and four minor ones. The coordinator traced all seven in the code, and `29b09280` fixes them. The verdict is
approve-with-nits: the page is accurate about what exists, and what remains open is listed on the page itself.

## Scope of Change

- Files changed: 1 (+254 / -0), plus this review file
- Areas touched: web_docs
- Commits:
  - `e90deccd` docs(web_docs): design for news and podcasts linked to topics, decisions, bills and officials
  - `485bbe5f` docs(web_docs): name the contact email variable in the news design
  - `3af5fcbe` docs(pr-1668): auto-write rubric review [skip review]
  - `29b09280` docs(web_docs): tighten the news design after review
  - `e3ba3c96` docs(pr-1668): auto-write rubric review [skip review] (replaced by this file)
- Range reviewed: `997cede6..29b09280` (subagent read `997cede6..485bbe5f`; the coordinator read the fix commit)

## CI Status

Read on `485bbe5f`. The checks run again on the head commit, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. No key, token, password or credentialed URL in the diff.
- Fabricated data in a served path: clean. Nothing under `api/` or `web_app/src/` changes.
- Personal data: clean. No email or street address in the diff. The page names the environment variable that will
  hold a contact email, not its value.
- Privacy and data ethics: clean. The page restricts person links to `person_government`, withholds passages that
  may name a private person, and forbids login, paywall and terms-forbidden collection.
- Destructive or bulky data changes: clean.

## Strengths

- Every link rule reuses a matcher the warehouse already runs, so no language model or paid compute is needed.
- Each proposed `public` mart names its grain, primary key and foreign keys, and carries `state_code` and `state`.
- What was not verified (outside services' quotas and terms) is listed on the page with how it will be settled.

## Findings

All line numbers are in `web_docs/docs/development/news-podcast-linking-design.md` at `485bbe5f`.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **Lines 45-48: the redaction claim was stronger than the code.** The page said a passage "the redactor can't
   settle isn't served". `NameRedactor.redact` (`packages/core-lib/src/core_lib/privacy/names.py:245`) only returns
   text and has no such outcome. `redact_person_names` acts only after a spoken cue, and the bare-name rule
   (`names.py:363`) needs the first name on the given-name list, so "resident Jane Smith said" can pass whole.
   Fixed in `29b09280`: the page now calls both passes heuristics and adds a "Passage gate" (`is_servable`), with
   no passage served until its known-answer tests pass.
2. **Line 79 against lines 35-36: `raw` could hold a full article.** A feed entry can carry its full text, and the
   existing press-release loader lands the whole `description`
   (`packages/ingestion/src/ingestion/data_centers/community_events.py:481`). Fixed in `29b09280`: `raw` keeps
   named metadata fields only, with a pytest for it. The existing loader is #1669.
3. **Line 168 against lines 45-47: two tests contradicted each other.** "Every `match_text` is found in the stored
   text" could not hold once passages were redacted. Fixed in `29b09280`: matching and its test run on the landed
   text in the intermediate layer; the marts hold the redacted copy.

### 🔵 Nits / suggestions (Minor)

4. **Line 135: "Both models call one shared macro."** No such macro exists; the rule is inline in
   `dbt_project/models/marts/meeting_bill_link.sql`. Fixed: the page says so and lists the move in step 3.
5. **Lines 127-129: topic thresholds were left out.** `int_decision_topic.sql:33-41` needs two different phrases
   for a CivicSearch topic and one hit for a curated topic; `topic_legislation_bill.sql:77` allows an "s"/"es"
   plural. Fixed: the page states them.
6. **Line 105: `news_item_decision.event_decision_id` had no test.** `_schema_decision_context.yml:41-45` uses a
   `relationships` test at `warn` for the same case. Fixed: the page adds it.
7. **Lines 138-141: the official rule ignored a null `jurisdiction_id`.** It is null for legislators
   (`_schema_person_government.yml:58-64`). Fixed: legislators link by state and title; a local official with a
   null value gets no link.

Still open, by design: the gate's attribution word list is a proposal, and step 2 tunes it on known answers.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/1667-news-podcast-linking-design`; `Closes #1667`; the issue has the four parts; follow-up is #1669 |
| Conventional Commits | Yes | Every commit, the bot's two included; agent commits carry the co-author trailer |
| No fabricated data | Yes | No served path changes; the page requires verbatim passages only |
| New Python in `packages/` | Yes | Proposes `python -m ingestion.news.<module>` CLIs; nothing in `scripts/` |
| dbt for transformations | Yes | All matching is proposed in dbt |
| Naming | Yes | `state_code` and `state` on every mart; `website_url`; no `dim_`/`fact_` names |
| Keys | Yes | Each proposed `public` mart lists a primary key and foreign keys |
| Calendar years | n/a | No year column proposed |
| Scope label matches filter | Yes | Pages read `?state=&city=` and show it in the label |
| Match evidence on filtered tiles | Yes | `ts_headline` passage; `evidence_withheld` says so when no quote can be shown |
| Docs | Yes | `web_docs/docs/development/`, kebab-case, frontmatter |
| Telemetry and logging | n/a | No code |
| Tests | n/a | No behaviour change; the page lists the tests each step adds |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage

No code changes, so no tests were added. Run locally: the page compiles with the docs site's MDX compiler
(`@mdx-js/mdx`) at `29b09280`, and the four scans above. The full Docusaurus build was not run locally; the
Documentation Build check passed on `485bbe5f` and runs again on the head commit.

## Verdict

**approve-with-nits.** Nothing blocks the merge. The seven findings are fixed on the branch; the fix commit was read
by the coordinator, not re-read by the subagent.
