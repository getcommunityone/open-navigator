---
pr: 2358
branch: docs/2294-help-agent-design
title: "docs(development): help agent tools design (find_help, local_issue, get_service)"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: coordinator
verdict: approve
---

# PR Review: docs(development): help agent tools design

## Summary
This PR adds the design page that #2294 asks for before any code. It covers:
- the agent loop: place → need → resources → next step;
- three MCP tools, each with inputs, outputs, its source, and whether that source is built;
- the `public_service_link` contract (PK and FK);
- the privacy rules and a build order.

Each missing source has its own follow-up issue (#2354–#2357). The page is marked "proposed", for the owner to
approve before tool code. It changes no code and no agent rules. Approve.

## Scope of Change
- 1 docs file, plus this review.

## Scans
- **Secrets:** clean.
- **Fabricated data:** clean. The page lists no figures; it says to return "not available" when there is no source.
- **Personal data:** clean. The page sets the rules:
  - nothing about the person is stored or traced;
  - DV shelters are never shown by distance;
  - officials appear at their official contacts only;
  - nothing is filed, paid for or submitted on anyone's behalf.
- **Destructive changes:** none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- **Dental source.** The `dental` need has no follow-up issue yet. The page says one will be opened once HRSA's
  service-level data is found.
- **Tool names** stay provisional until the owner approves the page, as the issue says.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | #2294 (`Refs`, because the tools come later) |
| Docs location and frontmatter | ✅ | `web_docs/docs/development/`, kebab-case, frontmatter |
| Decisions written down | ✅ | A "Decisions" section |
| Follow-ups as issues | ✅ | #2354 #2355 #2356 #2357 |

## Verdict
approve
