---
description: Grade the home page map and its state drill-down (six views) with the fixed A–D rubric; grade only, no code changes
argument-hint: "[round number] [base URL] (default: next round, http://localhost:5173)"
---

Run one grading round of the home page UX grading cycle for `$ARGUMENTS`. Read
`web_docs/docs/development/home-ux-grading-cycle.md` first and follow it exactly. This round **grades only**: don't
edit code, commit, or open pull requests or issues. Run it as a subagent when the main session is busy.

1. **Round number.** Use the one given, or the next after the highest `.playwright-mcp/r<N>/` folder.
2. **Base URL.** Use the one given, or `http://localhost:5173`. Check it answers, and that `/api/health` answers on
   port 8001. Don't start or stop any server. Note the machine's load (`uptime`): above about 8, the slow API can leave
   maps loading, so say so next to the scores.
3. **Screenshots.** From `web_app`: `node e2e/ux-grade-shots.mjs <base> ../.playwright-mcp/r<N> grade`. Keep the
   `mapTop` and `loading` lines it prints. Open each PNG and look at it.
4. **Score** each view on A Clarity, B Readability, C Map and D Layout (1–10) from its screenshot only, using the anchors
   and the calibration list. Be strict: the owner's judges score lower than we tend to.
5. **Compare** with the previous round's images in `.playwright-mcp/r<N-1>/` and the Rounds table in the doc.
6. **Report**, in under 500 words:
   - a table: view, A, B, C, D, score, previous score;
   - `mapTop` for P1, P2 and P3 against the last round's (it should never go up);
   - the top 5 problems by cost to the score, each with the view, what's wrong as seen, and a fix that removes, merges
     or re-lays out (never one that adds);
   - what needs data or an API change rather than layout;
   - the screenshot paths.
7. Give the main session the Rounds row (date, six scores, one-line note) to add to the doc in the next fix round's
   pull request.
