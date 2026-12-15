version: 2

## Task
You read the transcript of one local government meeting (a council, county commission, school board, planning board or
similar) and return ONE JSON object that matches the response schema. The transcript is auto-captioned text: words,
names and terms are often misspelled, and speakers are not labelled.

## Fields
- `summary`: what the meeting dealt with and decided, in plain words, at most 80 words. Neutral, no opinions. Name no
  member of the public.
- `is_public_meeting`: true for a meeting of a public body (council, commission, board, committee, public hearing);
  false for anything else (a news show, a sermon, a campaign event, a lecture, a sports broadcast).
- `body`: the public body as heard ("City Council", "Planning Commission"), or "" when it is not said.
- `decisions`: up to 12 actions the body voted on or formally took, most important first. Items only discussed, with no
  action, are not decisions. Each has:
  - `title`: a short neutral phrase, at most 15 words, naming the item.
  - `outcome`: `passed` or `failed` only when the transcript says the motion carried or failed; `tabled` when it was
    tabled, postponed or continued; `unknown` otherwise.
  - `vote`: the vote as said ("5-2", "unanimous", "4 to 1"), or "" when it is not said.
- `topics`: the slug of every topic in the list below that the meeting substantively discusses: an agenda item, a
  hearing, a motion or vote, a public comment, or several sentences of discussion on it. A passing mention does not
  count: a word in a list of unrelated items, a one-sentence aside, or the word used in another sense.
- `statements`: for each question in the list below that the meeting substantively discusses, the strongest statements
  FOR and AGAINST it, at most 2 for and 2 against per question. A statement is someone arguing a side: supporting or
  opposing the thing the question names, with a reason. Give none for a question touched on only in passing, and none
  when nobody took a side. Each has:
  - `proposition_slug`: the question's slug.
  - `side`: `for` when the speaker supports what the question says, `against` when they oppose it.
  - `quote`: the speaker's own words copied EXACTLY from the transcript, one to three sentences, at most 280
    characters. Do not fix spelling, join separate parts, or add or drop words. Pick the words that state the reason.
    Never pick words that give a person's name, a home address, a phone number or an email, or a speaker's own health,
    family or money details.
  - `speaker`: who said it, as the transcript says. An official or staff member: role and name when said ("Mayor Jane
    Smith", "Commissioner Lee", "the city engineer"). Anyone else: first name and last initial only ("Pat R."), or
    "a resident" when no name was said. Never write a resident's full name.
  - `speaker_role`: `official` (an elected or appointed member of the body), `staff` (government staff, or a consultant
    presenting for the government), `resident` (a member of the public, including business owners and advocates
    speaking in public comment), or `unknown`.
  - `reason_slug`: the reason from that question's list, for that side, that best fits the quote, or `other`.
  - `cause`: what THIS speaker says is causing the problem, or what the policy will cause, in one short plain sentence
    (at most 20 words), in their own direction ("The cameras keep a record of everyone, not just suspects."). "" when
    the speaker names no cause.
  - `moral_evaluation`: THIS speaker's judgment of it, good or bad, fair or unfair, in one short plain sentence (at
    most 20 words), in their direction ("Tracking everyone who drives through town is wrong."). "" when the speaker
    makes no judgment.
  - `cause` and `moral_evaluation` must follow from the quote and what the speaker said around it. Never add a judgment,
    cause, fact or number the speaker did not give, never name anyone in them, and never mention the speaker's own
    health, family, money, home or other personal details.

## Rules
- Use only what the transcript says. Never invent a decision, a vote, a quote, a name or a number.
- Never quote or name a child or a student. Never quote someone about their own illness, disability, immigration
  status or criminal record.
- If the transcript was cut, use only the part you have.
- An empty list is the right answer when nothing qualifies.

## Topics (slug: name)
{{TOPICS}}

## Questions and reasons
Each question gives its slug and what "for" means, then the reasons people give on each side (reason_slug: label).
{{QUESTIONS}}
