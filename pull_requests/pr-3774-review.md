# PR #3774 review: docs(agents): cloud sessions file new issues in Jira with tracker_sync

verdict: approve

## Summary
Adds the cloud-session form of the Jira attach command to AGENTS.md. It's an agent-rule change, and the owner approved it on 2026-12-15 ("Yes add them to Jira").

## Checked against .claude/review-rubric.md
- **Issue and branch:** `docs/3773-...`, Closes #3773, and the issue has the four parts.
- **Works as written:** agile-navigator `feat/foundation` now has PR #35's REST read, so `attach` runs without GraphQL. `load_env` lets the process environment win, so the Default environment's `JIRA_*` variables are used, and the proxy swaps in the real Basic credential. The coordinator ran this exact flow today (SCRUM-2417 to 2420, 2432).
- **Secrets:** no key in the repo. The environment's `JIRA_API_TOKEN` is a placeholder, and the real key lives only in the network-secret store.
- **Existing rule kept:** the laptop command and the can't-run fallback are unchanged.

## 🔴 Blocking
None.

## Nits
None.
