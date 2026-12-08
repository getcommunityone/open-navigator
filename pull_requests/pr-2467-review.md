# PR #2467 review

verdict: approve-with-nits

- Closes #2464. The branch name matches the convention. The issue has all four parts.
- The data comes from `public` only (`topic_meeting_year`, `recorded_meeting_year`). The read is fail-soft. Years are sent as strings per the Calendar Years rule. A missing year or a share over 100% is null, never invented (No Fabricated Data).
- The rising title compares shares, not raw counts, so a partial current year is fair, and it is gated by meeting floors and a lead. A lean still outranks it.
- No headline contains "population"; a test sweep checks this.
- Scope label: the national titles name America; there is no rising title for a city, because the counts are the state's.
- Nit: "Texas's" in the subhead could read "Texas'". The wording "more and more" replaces the issue's "more than ever", since two years can't show "ever".
- Docs are updated in the same PR. No privacy impact.
