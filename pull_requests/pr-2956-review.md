---
pr: 2956
verdict: approve-with-nits
---
# Review: PR #2956

Adds Data Centers Atlas as a third hearing-lead tracker (#2948), under the publisher's 2026-12-09 permission (#2570).

**Rules**
- Scraping: one page per run, identified as open-navigator. Robots.txt allows all crawlers. The VPN bot check gets one plain home-line request and stops if it repeats; nothing solves a challenge (AGENTS.md, owner rule 2026-12-08). Tested.
- Permission scope: only the date, place, title-as-body and official notice link reach the leads. The tracker's text is never served (existing pipeline). citations.md states the credit and what isn't covered.
- Data: SQL shaping stays in dbt. Python only splits the where-line and maps the state name with the existing `STATE_CODES`.
- Docs updated in the same PR.

**Nits**
- The Atlas title is used as both `body_name` and `topic`. Body names will read like "Cochise County SU26-22 data center hearing" until a body is parsed out.
- `(re.search(...) or [None, None])[1]` works but reads awkwardly.

No blocking findings.
