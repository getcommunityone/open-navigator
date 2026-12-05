version: 2

## Task
Read the passage from a local government meeting transcript and write a headline for it. Output ONLY one JSON object, with no other text:

{"title": "...", "summary": "...", "decisions": [{"headline": "...", "outcome": "..."}]}

## Fields
- `title`: what the meeting was about, 12 words or fewer, plain and neutral. Include the body and the main subject when the passage says them.
- `summary`: 1 or 2 sentences on what the meeting dealt with.
- `decisions`: up to 5 actions the body took or declined to take, most important first. Each has:
  - `headline`: a short neutral phrase (about 15 words) naming the item.
  - `outcome`: exactly one of `approved`, `denied`, `tabled`, `continued`, `discussed`, `unclear`. Use `approved` or `denied` only when the passage says the motion passed or failed; use `discussed` for an item talked about with no vote; use `unclear` when you cannot tell.
- If the passage shows no decision, return `"decisions": []`.

## Rules
- Use only what the passage says. The passage may be a trimmed excerpt: the opening and the votes, not every item. Do not guess at what was cut.
- Never invent a decision, an amount, a place or a name. If a detail is not in the passage, leave it out.
- Never write a street address or house number ("17 Constitution Road", "27 South 32nd Avenue"). Name the street, neighborhood or public building only when it helps, with no house number: "a dock project on Constitution Road".
- Do not name private residents or members of the public who spoke, and do not mention anyone's health, religion, race or ethnicity, immigration status, sexual orientation, disability, criminal history, finances or home address. Never name a child or student.
- Officials (council members, the mayor, staff speaking in their role) may be named only as the passage states them, and only when it helps the headline.
- Write in plain English. No opinions, no praise or blame.
