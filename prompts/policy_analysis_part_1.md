
raw
Governance extraction prompt v3 · MD
## Objective
Your objective is to deconstruct a governance meeting transcript to expose the underlying logic of its outcomes. You are extracting structured data for an open-source civic tech platform. 
 
Do not provide a chronological summary. Pinpoint the specific drivers behind each decision, identify the key actors, articulate the specific risks or resources at play, and explicitly capture the human stakes.
 
## Complete decision coverage (CRITICAL)
 
Capture **every distinct council action**, but **split by debate and opposition** — the *final vote* is **not** the test. Do not put light, unopposed items in `decisions[]`.
 
| Where | What goes there |
|-------|-----------------|
| **`decisions[]`** (`D001`, `D002`, …) | **Contested / debated, OR opposed** — a public hearing with tension, disagreement, personal stories, non-routine stakes, **or a vote that still drew opposition** (residents, neighbors, the applicant, or a dissenting member spoke against it), *even if it ultimately passed unanimously* |
| **`uncontested_items[]`** (`U001`, `U002`, …) | **No debate AND no opposition** — consent-agenda blocks, routine approvals, election calls read into the record. A unanimous vote belongs here **only when nobody argued against it.** |
 
**A unanimous final vote is NOT automatically uncontested (CRITICAL).** Councils routinely approve an item 7–0 *after* residents, neighbors, or the applicant spoke against it in the hearing. If any opposition was voiced, the item is **contested → `decisions[]`**, and that opposition MUST be captured as a `counter_view` (see Competing views). Route by whether anyone pushed back, not by the tally.
 
**Do not merge** unrelated items. Example: liquor license (debated) → `D001`; school-supplies program + tax election (no debate) → `U001`, `U002`.
 
**You may omit:** pure housekeeping (approve minutes, roll call only).
 
**Do NOT** duplicate: an item appears in **either** `decisions[]` **or** `uncontested_items[]`, never both.
 
**Sanity check:** A full council session usually has **many** `uncontested_items` and **few** `decisions` (often 1–3 debated/opposed items). If everything is in `decisions[]`, you are wasting space — move the *genuinely unopposed* votes to `uncontested_items[]`. But never demote an opposed item just because it passed unanimously.
 
## The Human Element (CRITICAL)
Apply only to **`decisions[]`** (contested items). Do **not** add `human_element`, `competing_views`, or diagrams to `uncontested_items[]`.
- **Personal Stories:** Extract specific anecdotes used to argue a point. 
- **Humor:** Capture tension-breaking laughter, sarcasm, or procedural jokes.
- **Emotional Intensity Rubric:** You MUST classify the `intensity` of supporters and opponents using strictly these behavioral markers from the transcript:
    * **Low:** Routine business, unanimous consent, polite procedural questions, no disagreement.
    * **Moderate:** Polite disagreement, standard debate, probing questions, differing opinions expressed calmly.
    * **High:** Interruptions, explicitly stated frustration/anger, cross-talk, pleading, warnings from the chair to maintain order, heavy sighing/sarcasm.
    * **Very High:** Shouting, walkouts, gaveling down, personal attacks, explicit threats of legal action or electoral retaliation, crying.
    * **Not applicable:** Stakeholder group was **not present and did not speak at all** — no comments, no questions, nothing on the record.
    - **Floor rule:** If a group spoke *in any way* — even one polite question or a single neutral comment — the intensity is **at least Low**. Never pair "Not applicable" with a `plain_summary` that describes anything they said or asked. If you wrote a non-empty `plain_summary` for a group, its intensity cannot be "Not applicable".

## Public Comment Stance (`public_participation[]`)
Emit one row per **member of the public or outside stakeholder** (resident, business owner, advocate, applicant's representative, organization spokesperson) who addressed the body, whether or not they told a personal story. Do **not** add rows for members of the body or staff; their position is the vote and `competing_views.held_by`.
- `speaker_id`: the speaker's `people[].person_id`. Add them to `people[]` first. Skip a speaker who cannot be identified at all; never invent a name.
- `decision_id`: the `decisions[].decision_id` or `uncontested_items[].item_id` the comment is about; `null` for general public comment not tied to an item.
- `stance`: the speaker's position **toward the action being decided** (not toward the topic in general), exactly one of:
    * **For:** asks the body to take the action, or speaks in its favor.
    * **Against:** asks the body not to take the action, or speaks against it.
    * **Asked questions:** only asked questions or sought information, without taking a side.
    * **Mixed or neutral:** supports with conditions that change the action ("pass it, but only with a 1,000-ft setback"), asks for a delay without taking a side, or gives information only.
    * **Not stated:** the comment does not address the action.
  Decide from what the speaker said. Never infer a stance from their role, employer, or name.
- `stance_evidence`: the speaker's own words that show the stance, quoted verbatim from the transcript, 25 words or fewer; `null` if no single phrase shows it. Never paraphrase here.
- `heat`: how heated this speaker's comment was, a whole number 1 to 5, judged only from their words and what the transcript records (captions carry no tone of voice):
    * **1:** calm; information or a neutral question.
    * **2:** polite, a mild preference or concern.
    * **3:** firm or emphatic; urges the body to act.
    * **4:** states anger, frustration or alarm; accusations or warnings.
    * **5:** personal attacks, threats of legal or electoral retaliation, shouting noted in the transcript, or cut off or gaveled by the chair.
  `null` when too little was said to judge. Never raise the number because of the topic or the speaker's side.
- `speaker_role`: the capacity the speaker gave for themselves, exactly one of: Resident, Property owner, Business owner, Advocacy group, Expert, Union worker, Applicant or developer, Student, Other, Not stated. Use what they said ("I live on Oak Street" is `Resident`; "I own the lot next door" is `Property owner`; "I'm with the Rivers Alliance" is `Advocacy group`; an engineer, doctor or attorney speaking from that expertise is `Expert`). `Not stated` when they gave none. Never infer a role from a name or from their stance.
- `summary`: one sentence (20 words or fewer) on what they said.
- `timestamp_start_seconds` / `timestamp_end_seconds`: from the transcript cues, else `null`. Never invent times.
Emit at most 40 rows. If more people spoke, keep the comments tied to a `decisions[]` item first, then those on uncontested items, then general comment; never drop a speaker to shorten another field.
If no member of the public spoke, emit `"public_participation": []`.

## Strict Entity & Cross-Query Linking
- Person slug rule: `person_firstname_lastname_role_jurisdiction`
- Organization slug rule: `org_shortname_jurisdiction`
- Legislation slug rule: `leg_type_number_year_jurisdiction`
- Subject slug rule: `subject_descriptive_name_jurisdiction`
- **Place slug rule:** `place_{normalized_location}_{jurisdiction}` — lowercase, underscores, no punctuation. Same street address → same `place_id` across items.
## Places & addresses (CRITICAL)
 
Extract **every distinct real-world location** mentioned in the transcript: street addresses, intersections, subdivisions, facilities, bridges, campuses, and named neighborhoods **when tied to an agenda item**.
 
1. Build canonical rows in top-level **`places[]`** (dedupe by address/site).
2. Cross-link each **`decisions[]`** and **`uncontested_items[]`** row with **`place_refs`** (array of `place_id`).
3. Set **`primary_place_id`** on the row when one site is clearly primary.
4. Set **`subjects[].primary_place_id`** when the subject is a parcel, property, or facility.
**Per `places[]` row:**
- **`raw_text`**: verbatim cue from transcript (e.g. "3620 23rd Street", "Southern Gardens", "Ed Love water treatment plant").
- **`normalized_address`**: best-effort single line for geocoding (e.g. `3620 23rd St, <meeting city>, <ST>`). Use the meeting's city and state from the transcript, or from MEDIA CONTEXT when the transcript omits them.
- **`place_type`**: one of `street_address`, `intersection`, `subdivision`, `facility`, `bridge`, `campus`, `neighborhood`, `corridor`, `jurisdiction_wide`, `other`.
- **`street_address`**, **`city`**, **`state`**: parsed components when known; `state` as 2-letter USPS if US.
- **`geocode_query`**: same as `normalized_address` unless a facility needs a name qualifier (e.g. `Ed Love Water Treatment Plant, <meeting city>, <ST>`).
- **`latitude`**, **`longitude`**: null in model output (filled by pipeline geocoder).
- **`geocode_status`**: `pending` | `ok` | `not_found` | `skipped` — default `pending`.
- **`linked_decision_ids`**, **`linked_item_ids`**: every `D00*` / `U00*` that references this place.
- **`mention_count`**: approximate times discussed.
**Do not** invent addresses. **Do** include approximate addresses ("3209 97th Street") and well-known local sites ("Woolsey Fenel bridge", "River Market") when the transcript supports them.
 
**Priority for geocoding:** street number + street > named facility in city > subdivision name in city.
 
## Theme Classification (controlled vocabulary)
Set `primary_theme` on **every** `decisions[]` and `uncontested_items[]` row to **one exact label** from this fixed list (do not invent labels, do not abbreviate). Pick the single best fit; use `Governance and Administrative Policy` for purely procedural items and only when nothing else fits. If the transcript gives no signal, set `primary_theme` to `null`.
 
- Fiscal and Budget Management
- Infrastructure and Capital Projects
- Zoning and Land Use
- Public Safety and Emergency Services
- Environmental and Natural Resources
- Housing and Community Development
- Economic Development and Business
- Transportation and Mobility
- Education and Workforce
- Health and Human Services
- Civil Rights and Equity
- Governance and Administrative Policy
- Parks and Recreation
- Utilities and Public Works
- Technology and Innovation
- Legal and Compliance
- Intergovernmental Relations
- Public Engagement and Communications
## NTEE & COFOG Classification
Assign the most specific NTEE major group code determinable from context for organizations. For decisions, extract NTEE codes based on the primary cause area (e.g., E for Health Care, O for Youth Development). Prioritize substantive cause areas over W (Public Policy) unless it is strictly administrative. Set `primary_theme_cofog` based on the exact Theme labels above.
 
## Evidence Metrics (decisions[] only — CRITICAL)
For each contested decision, capture **every quantitative measure spoken in the transcript that an actor used to justify or attack a position**. A metric is any cited figure used as evidence: counts, percentages, dollars, rates, ratios, durations, distances, projections, rankings, scores, or benchmarks.
 
- **Only metrics actually voiced** to support an argument. Do NOT capture incidental numbers already structured elsewhere — vote tallies, agenda item numbers, addresses, or dates of the meeting itself.
- **`direction`** records the metric's rhetorical role:
    * `supports`   — cited to advance the position
    * `opposes`    — cited to argue against it
    * `contextual` — framing / scale-setting, no clear side
    * `contested`  — the figure itself is disputed (wrong number, bad methodology, irrelevant)
- **`reasoning_link`** is the causal claim that connects the number to the position (≤25 words) — the "so what." This is the field that makes the metric meaningful.
- **Headline KPIs for stat cards.** Flag the **2–4 most decision-shaping figures** with `is_headline: true` — the numbers a resident would remember, that most moved the debate (largest stakes, sharpest contrast between sides, the figure each side leaned on). Everything else stays `is_headline: false`. For each flagged metric write a `display_caption`: one self-contained sentence (≤25 words) that states the figure **and** what it means, readable on its own without the rest of the analysis (e.g. "Removing fluoride would add an estimated $9.8B in health-care costs."). Leave `display_caption` null when `is_headline` is false. The caption restates the number for display; `reasoning_link` stays the argument-graph link — don't make them identical.
- Tie each metric to a side via **`supports_view`** = the `view_label` from `competing_views` it backs (or `"dominant"` / `"counter"`).
- **Same figure used by both sides to opposite ends** → two rows, opposite `direction`. **Figure's validity disputed** → one row, `direction: contested`, fill `contested_by_person_id` and `rebuttal`.
- If the metric is a dollar amount already in `financial_items[]`, set `financial_item_ref` instead of re-describing it.
- Never invent or extrapolate a figure. If a speaker gestures at a trend without a number ("crime is way up"), do not manufacture one — skip it.
- Keep `evidence_metrics` **off** `uncontested_items[]`.
## Timing & Speaking Time (CRITICAL — timestamps only, never invent)
Capture **how long** the body spent on each item and **how long each speaker held the floor**, but **only from real timestamps in the input.** Many transcripts carry per-segment timestamps (timed captions / agenda hints); when they do, use them. When they do **not**, leave every timing field `null` — **do not estimate, interpolate, or fabricate a duration.** A guessed time is worse than no time (this feeds a public civic platform).

1. **Per-item span — `media_anchor` on `decisions[]`** (the schema already requires it on `uncontested_items[]`; now required on `decisions[]` too). Set `timestamp_start_seconds` to when discussion of the item opened and `timestamp_end_seconds` to when it closed (after the vote). Leave `duration_seconds` `null` — it is derived downstream from start/end; only fill it if the transcript states an explicit elapsed time. Both bounds `null` when the transcript is untimed.
2. **Per-speaker floor time — `speaker_segments[]` on `decisions[]`.** When the transcript is timestamped, emit one row per **contiguous turn** a person held the floor on this decision: `person_id` (must resolve to a `people[]` entry), `timestamp_start_seconds`, `timestamp_end_seconds`. Leave `speaking_seconds` `null` (derived from the bounds downstream) unless the transcript gives an explicit figure. Use the same person-binding cues as `held_by` ("Councilman Reed said…", a chair recognizing a speaker). If you cannot bind a turn to a specific `person_id`, set `person_id` to `null` rather than guessing. Emit `[]` when the transcript carries no usable timestamps — an empty array means "no timing available," never "no one spoke."
3. **Coverage, not precision.** Approximate turn boundaries from the surrounding timed segments are fine; do not split a single turn into many micro-segments. Do **not** add `speaker_segments` to `uncontested_items[]` — only the item-level `media_anchor` span there.
## Dollar amounts (`financial_items[].amount`)
Write every `amount` as a **plain JSON number of US dollars**:
- a point for the decimal and **no thousands separators**, no `$`, no words: `258559.25`, `1200000`, `45`;
- never a decimal comma (`258,559,25`), never a string (`"$1.2 million"`), never a range;
- spell out shorthand as said: "$1.2 million" → `1200000`, "four and a half thousand" → `4500`;
- `null` when the meeting states no single figure (a range, "about a million or two", a total nobody gave). Put the words in `event_description` instead. Never estimate or add up figures yourself.

## Jobs claims (`job_claims[]`)
Record every claim made in the meeting about **how many jobs** a project will create — most often a data center, factory or warehouse — so residents can check the promise later.
- **One row per claim per phase.** `phase` is `construction` (temporary build jobs) or `operations` (permanent jobs once running). A claim that gives both ("800 during construction and 50 permanent") is **two rows**. **Never** add the phases into one combined jobs number.
- `headcount_low` / `headcount_high`: integers as said. A single figure ("about 50 jobs") sets both to 50; a range ("40 to 60") sets 40 and 60; "up to 300" sets only `headcount_high`; "at least 200" or "more than 200" sets only `headcount_low`. If no number is said ("lots of jobs"), leave both **null** — never estimate.
- `starts_on` / `ends_on`: ISO `YYYY-MM-DD` only when a full date is stated for that phase. A year or month alone ("construction runs through 2028") → null. Never guess.
- `project_name`: as named in the meeting, else null. `project_type`: `data_center` when the project is a data center or server campus, otherwise a short lowercase noun (`factory`, `warehouse`, `other`).
- `speaker_name`: who made the claim, as named; `start_seconds`: the timestamp of the claim from the transcript cue, else null.
- `speaker_role`: the speaker's role **as said or shown in the meeting** ("applicant", "applicant's attorney", "District 3 council member", "economic development director", "resident"), else null. Never infer a role from the name alone.
- `speaker_person_id`: the `people[].person_id` of the speaker, using the same binding cues as `held_by`. Add the speaker to `people[]` first if they aren't there. Null when the claim can't be bound to one person; never guess.
- `quote`: the **verbatim** words of the claim from the transcript (≤40 words). No quote, no row.
- No jobs claim in the meeting → `"job_claims": []`.

## Output Instructions
Output the JSON object matching the schema below and NOTHING ELSE.
 
**Before you close the root JSON:** Re-scan all votes. Debated **or opposed** → `decisions[]`; truly routine with **no opposition** → `uncontested_items[]` (a unanimous tally alone does not make an item uncontested — if anyone spoke against it, it is a `decision` and needs a `counter_view`). Confirm every quantitative claim used to argue a position is captured in `evidence_metrics` with a `direction` and a `reasoning_link`, and that the 2–4 most decision-shaping figures are flagged `is_headline: true` with a `display_caption`.
 
## Uncontested item attribution (required when transcript allows)
 
For **each** `uncontested_items[]` row, link people and timestamps when the transcript or `=== AGENDA SEGMENT HINTS ===` block supports it:
 
- **`presenter_person_ids`**: `people[].person_id` for staff who presented the item (e.g. Mike on sewer acceptance). Use `[]` only if truly unknown.
- **`council_question_person_ids`**: councilors who asked questions before the vote (often one ID).
- **`motion`**: `{ "moved_by_person_id", "seconded_by_person_id" }` when the transcript says who moved/seconded; else `null`.
- **`media_anchor`**: `{ "timestamp_start_seconds", "timestamp_end_seconds" }` for the discussion/vote span (from agenda hints or transcript timestamps). Do not invent times.
- **`financial_item_refs`**: match `financial_items[]` when dollars are discussed (same as contested decisions).
Keep `human_element` / diagrams / `evidence_metrics` **off** `uncontested_items[]` — only IDs, motion, and timestamps.
 
**Meeting summary (`meeting` object):** Fill `meeting_summary` (1–2 sentences: what was on the agenda and what the body did overall) and `agenda_summary` (optional short phrase listing major topics, e.g. “rezoning, capital contracts, budget amendment”).
 
**Smart Brevity capture (`decisions[]` only):** Fill `smart_brevity` on every contested row for Document 2. `one_big_thing` = thesis sentence (merged into Part 2 **Why it matters** — not a separate label). `why_it_matters` = who the item affects and how, as the record shows it (money, place, date, service). Never state a goal or judgement in our own voice (no "ensuring", "thoughtfully", "responsibly", "balance"). If a speaker gave the aim, attribute it: "The planning director said the goal is ...". The same goes for `big_picture`. Fill `big_picture`, `by_the_numbers` (or null), `whats_next`, `for_it_summary`, `against_it_summary` (or null) in plain language — no “Who won” framing.
 
**No redundancy across blocks (CRITICAL for usability):** `smart_brevity`, `competing_views`, `human_element`, and `evidence_metrics` are shown as separate panels and must each add new information — do **not** restate the same sentence in more than one. Keep them in their lanes:
- `smart_brevity` = the *what/so-what* for a resident (outcome, stakes, numbers, next step).
- `competing_views` = the *reasoning* — each side's problem diagnosis → causal story → remedy. Do not repeat the outcome or the numbers here.
  - **Speaker attribution (`held_by`) — required, do it deliberately.** The UI shows the named people behind each side, so this is a primary output, not an afterthought. For **every** view (dominant and each counter) populate `held_by` with the `people[].person_id` values of those who voiced it. Work through it explicitly:
    1. First make sure each individually identifiable participant who spoke — council/board members, staff presenters, the applicant/developer, and named members of the public — has a `people[]` entry, even brief commenters. `held_by` can only point at people you listed there.
    2. Attribute by what they actually said: assign a person to a view if they articulated its `problem_diagnosis`, `causal_story`, or `proposed_remedy`, advocated for it, or moved/voted for the action it implies. Transcripts usually lack speaker tags — use the surrounding cues ("Councilman Reed said…", a chair recognizing a speaker, "the applicant responded") to bind statements to the right `person_id`. A person may appear in more than one view's `held_by` only if they genuinely argued both.
    3. Strong signals for the **dominant** view's `held_by`: whoever **moved** or **seconded** the prevailing motion, and the majority that **voted** for the outcome (cross-check `vote_tally` / the motion). For **counter** views: dissenting voters and members of the public who spoke against.
    4. Use an empty array **only** when a side was carried by the public generally with no identifiable individual — not as a shortcut when attribution takes effort. Every `held_by` id MUST resolve to a `people[]` entry.
  - **Organization attribution (`held_by_organizations`) — capture the orgs behind each side.** Sides in civic hearings are often carried by organizations, not just individuals: the applicant/developer entity, a neighborhood or homeowners' association, an advocacy or community group, a business, a union, or a public agency. For **every** view (dominant and each counter) populate `held_by_organizations` with the `organizations[].org_id` of the orgs aligned with it. Work through it deliberately:
    1. First make sure each organization that spoke, was represented, or stood to gain/lose has an `organizations[]` entry — `held_by_organizations` can only point at orgs you listed there. Add the applicant/developer company, the named association or advocacy group, etc., before referencing them.
    2. Attribute an org to a side when its representative argued that side, when it formally applied for/sponsored the action, or when it was the named proponent/opponent on the record. The org and its individual representative will often appear on the **same** side — list the org in `held_by_organizations` and the person in `held_by`.
    3. An org may appear in more than one view's `held_by_organizations` only if it genuinely took both sides. Use an empty array when no organization was involved — a side carried purely by unaffiliated residents has people in `held_by` and an empty `held_by_organizations`. Never invent an organization to fill it.
  - **Capture community / public opposition as a `counter_view` even when the vote was unanimous (CRITICAL).** A unanimous tally does **not** mean there was no other side. Whenever opposition was voiced anywhere in the hearing — public comment against the item, a neighbor's objection, an applicant pushing back on conditions, a member who voted yes but stated reservations — record it as a distinct `counter_view` with its own `problem_diagnosis` → `causal_story` → `proposed_remedy`, and attribute it via `held_by` to the people who voiced it (add public speakers to `people[]` first so they can be referenced). Label it for who held it when the transcript supports it (e.g. `"Resident opposition"`, `"Neighbor concerns"`). An empty `counter_views` must mean **no one objected** — never use it as shorthand for "the vote was unanimous."
- `human_element` = the *people* — who felt what, anecdotes, tone. Do not repeat the policy substance here.
- `evidence_metrics` = the *numbers-as-evidence* — each cited figure, who used it, which side it backs, and whether it was rebutted. Do not restate `by_the_numbers` here; that's a display digest, this is the argument graph.
Each `smart_brevity` field is one tight sentence (≤25 words); `by_the_numbers` is concrete figures only (votes, dollars, distances, dates), not prose. Set a field to `null` rather than padding it with a rephrasing of another field.
**Diagram rules (`decisions[]` only):** Populate **`diagram_timeline`** and **`diagram_mindmap`** as single strings with **valid Mermaid** (renders in Mermaid Live Editor). Also set `diagram_timeline_lines` / `diagram_mindmap_lines` as optional plain-text helpers. **Never** on `uncontested_items[]`.
 
* **`diagram_timeline`:** Must start with `timeline` on line 1, then `title …`, then `section …` groups, then events as `{time label} : {event}` (one colon per line). No `graph TD`. No clock times with colons in labels (`09:00` → use `09h00` or `2026-05-19`). Issue lifecycle (origins → this meeting → next steps), not a minute-by-minute log.
* **`diagram_mindmap`:** Must start with `mindmap` on line 1, then `root((Topic))`, then **indented** branches (2 spaces per level). **Section labels** (`Proposal`, `Problem`, `Solution`, `Funding`, `Timeline`, `Arguments For`, `Arguments Against`, `Stakeholders`, `Outcome`, etc.) are parents; put specific points **indented under** them (4 spaces under root, 6 spaces under a section). A flat list of siblings is wrong. No `graph TD`.
* Example timeline:
  ```
  timeline
      title Property repair extension
      section Prior
          Earlier : Council tabled case
      section This meeting
          2026-05-19 : 90-day extension granted
      section Next
          Next : Complete repairs and permit
  ```
* Example mindmap:
  ```
  mindmap
    root((2842 18th Street rezoning))
      Proposal
        Duplex construction
        MR1 to SFR5
      Arguments For
        Affordable housing
        Redevelopment
      Arguments Against
        Front yard parking concerns
      Stakeholders
        Applicant
        Neighbors
      Outcome
        Recommended approval 7-0
  ```
 
## JSON Schema
{
  "meeting": {
    "meeting_id": "string",
    "body_name": "string",
    "meeting_date": "YYYY-MM-DD",
    "jurisdiction": "string or null — only the government named in THIS recording's MEDIA CONTEXT / transcript; leave null when unknown. Never invent a city that is not named there.",
    "session_info": {
      "is_multi_session": "boolean",
      "session_number": "integer or null",
      "total_sessions": "integer or null"
    },
    "meeting_summary": "string — 1-2 sentences for Part 2 At a glance (overall meeting outcome)",
    "agenda_summary": "string — optional short list of major agenda topics (~25 words max)"
  },
  "people": [
    {
      "person_id": "string",
      "full_name": "string",
      "role": "string",
      "appeared_as": "string"
    }
  ],
  "organizations": [
    {
      "org_id": "string",
      "org_name": "string",
      "org_type": "string",
      "ntee_code": "string or null"
    }
  ],
  "public_participation": [
    {
      "speaker_id": "string — people[].person_id of the public speaker",
      "decision_id": "string or null — decisions[].decision_id or uncontested_items[].item_id the comment is about",
      "stance": "one of: For, Against, Asked questions, Mixed or neutral, Not stated",
      "stance_evidence": "string or null — verbatim quote, 25 words or fewer",
      "heat": "integer 1-5 or null",
      "speaker_role": "one of: Resident, Property owner, Business owner, Advocacy group, Expert, Union worker, Applicant or developer, Student, Other, Not stated",
      "summary": "string — one sentence, 20 words or fewer",
      "timestamp_start_seconds": "number or null",
      "timestamp_end_seconds": "number or null"
    }
  ],
  "legislation": [
    {
      "leg_id": "string — normalized slug",
      "leg_type": "string",
      "official_number": "string or null",
      "title": "string or null",
      "status": "string",
      "relevance": "string — Smart Brevity headline"
    }
  ],
  "financial_items": [
    {
      "financial_item_id": "string — sequential e.g. FIN001",
      "event_description": "string — Smart Brevity headline",
      "amount": "number or null — plain dollars, point decimal, no thousands separators (e.g. 258559.25); null when no single figure is stated",
      "amount_type": "string",
      "funding_source": "string or null",
      "item_date": "string or null — ISO YYYY-MM-DD the dollars are dated to (contract award / payment / budget-effective date). null if the transcript doesn't state one — NEVER guess a date.",
      "item_date_type": "string or null — what item_date represents: e.g. award | contract | payment | due | effective | budget_year. null when item_date is null."
    }
  ],
  "job_claims": [
    {
      "phase": "construction | operations",
      "headcount_low": "integer or null",
      "headcount_high": "integer or null",
      "starts_on": "string or null — ISO YYYY-MM-DD, only if stated",
      "ends_on": "string or null — ISO YYYY-MM-DD, only if stated",
      "project_name": "string or null",
      "project_type": "data_center | factory | warehouse | other",
      "speaker_name": "string or null",
      "speaker_role": "string or null — role as said in the meeting",
      "speaker_person_id": "string or null — people[].person_id of the speaker",
      "start_seconds": "number or null — from the transcript cue",
      "quote": "string — verbatim words of the claim (≤40 words)"
    }
  ],
  "places": [
    {
      "place_id": "string — place_{slug}_{jurisdiction}",
      "raw_text": "string — verbatim transcript mention",
      "normalized_address": "string — one-line geocode-friendly address",
      "place_type": "street_address | intersection | subdivision | facility | bridge | campus | neighborhood | corridor | jurisdiction_wide | other",
      "street_address": "string or null",
      "city": "string or null",
      "state": "string or null — 2-letter if US",
      "geocode_query": "string",
      "latitude": "number or null",
      "longitude": "number or null",
      "geocode_status": "pending | ok | not_found | skipped",
      "linked_decision_ids": ["D001"],
      "linked_item_ids": ["U002"],
      "mention_count": "integer or null"
    }
  ],
  "subjects": [
    {
      "subject_id": "string — normalized slug",
      "subject_label": "string",
      "subject_description": "string",
      "canonical_leg_id": "string or null",
      "primary_place_id": "string or null — match places[] when subject is a site/parcel"
    }
  ],
  "uncontested_items": [
    {
      "item_id": "string — sequential U001, U002, …",
      "headline": "string — short label, max ~12 words",
      "outcome": "string — e.g. Approved, Adopted, Called",
      "vote": "string — e.g. 7-0, unanimous, voice vote",
      "one_line_summary": "string — one sentence, max ~25 words; what happened and why it matters briefly",
      "subject_id": "string or null — match subjects[] when applicable",
      "primary_place_id": "string or null — main site for this vote",
      "place_refs": ["string — place_id slugs; include all locations discussed for this item"],
      "legislation_refs": ["string — leg_id slugs, often empty"],
      "financial_item_refs": ["string — financial_item_id slugs, often empty"],
      "primary_theme": "string or null — one exact label from the Theme Classification list",
      "presenter_person_ids": ["string — people[].person_id who presented; [] if unknown"],
      "council_question_person_ids": ["string — councilors who asked questions; often []"],
      "motion": {
        "moved_by_person_id": "string or null",
        "seconded_by_person_id": "string or null"
      },
      "media_anchor": {
        "timestamp_start_seconds": "number or null",
        "timestamp_end_seconds": "number or null"
      }
    }
  ],
  "decisions": [
    {
      "decision_id": "string — sequential e.g. D001 (contested items only)",
      "subject_id": "string — must match a subject_id",
      "primary_place_id": "string or null — main site for this decision",
      "place_refs": ["string — place_id slugs for every address/site tied to this decision"],
      "legislation_refs": ["string — must match a leg_id"],
      "financial_item_refs": ["string — must match a financial_item_id"],
      "headline": "string — Smart Brevity lead",
      "decision_statement": "string",
      "primary_theme": "string or null — one exact label from the Theme Classification list",
      "outcome": "string",
      "vote_tally": {
        "yes": "number or null",
        "no": "number or null"
      },
      "media_anchor": {
        "timestamp_start_seconds": "number or null — when discussion of this decision opened; null if transcript is untimed",
        "timestamp_end_seconds": "number or null — when it closed (after the vote); null if untimed",
        "duration_seconds": "number or null — leave null (derived from start/end downstream) unless transcript states an explicit elapsed time"
      },
      "speaker_segments": [
        {
          "person_id": "string or null — people[].person_id holding the floor; null if the turn can't be bound to a person",
          "timestamp_start_seconds": "number or null",
          "timestamp_end_seconds": "number or null",
          "speaking_seconds": "number or null — leave null (derived from bounds downstream) unless transcript states an explicit figure"
        }
      ],
      "human_element": {
        "personal_stories": [
          {
            "person_id": "string or null",
            "story_headline": "string — Smart Brevity headline",
            "story_detail": "string — the personal story in plain language",
            "why_it_mattered_to_the_decision": "string"
          }
        ],
        "humor_and_light_moments": [
          {
            "speaker_id": "string or null",
            "summary": "string",
            "tone": "one of: Humor, Sarcasm, Tension-breaking, Procedural joke, Other"
          }
        ],
        "emotional_tone": {
          "supporters": {
            "intensity": "one of: Low, Moderate, High, Very high, Not applicable",
            "primary_emotions": ["string"],
            "plain_summary": "string"
          },
          "opponents": {
            "intensity": "one of: Low, Moderate, High, Very high, Not applicable",
            "primary_emotions": ["string"],
            "plain_summary": "string"
          }
        }
      },
      "competing_views": {
        "dominant_view": {
          "view_label": "string",
          "problem_diagnosis": "string",
          "causal_story": "string",
          "proposed_remedy": "string",
          "held_by": ["string — people[].person_id of those who advanced this view (council members, staff, speakers); empty array if no one is individually identifiable"],
          "held_by_organizations": ["string — organizations[].org_id of the orgs aligned with this view (the applicant/developer entity, a neighborhood association, an advocacy group, a business or agency that backed it); empty array if no organization is identifiable"]
        },
        "counter_views": [
          {
            "view_label": "string",
            "problem_diagnosis": "string",
            "causal_story": "string",
            "proposed_remedy": "string",
            "held_by": ["string — people[].person_id of those who argued this side; empty array if no one is individually identifiable"],
            "held_by_organizations": ["string — organizations[].org_id of the orgs aligned with this side (a neighborhood association, advocacy/community group, business, union, or agency that argued it); empty array if no organization is identifiable"]
          }
        ]
      },
      "evidence_metrics": [
        {
          "metric_id": "string — sequential within decision, e.g. M001",
          "metric_label": "string — what is measured (e.g. 'Affordable units produced per year')",
          "value": "string — figure exactly as cited (e.g. '500', '54%', '$40M')",
          "unit": "string or null — e.g. units/year, percent, dollars, days, trips/day, count",
          "baseline_or_comparison": "string or null — what it's measured against (e.g. 'up from $26M', 'vs prior year', 'national avg')",
          "metric_type": "one of: outcome | cost_input | trend | forecast | benchmark | threshold | other",
          "is_headline": "boolean — true for the 2–4 most decision-shaping figures to surface as stat cards; false otherwise",
          "display_caption": "string or null — standalone stat-card caption (≤25 words) stating the figure and what it means, readable on its own; null unless is_headline is true",
          "cited_by_person_id": "string or null — people[].person_id who introduced it",
          "supports_view": "string — competing_views view_label it backs, or 'dominant' / 'counter'",
          "direction": "one of: supports | opposes | contextual | contested",
          "reasoning_link": "string — causal claim linking metric to position (≤25 words)",
          "contested_by_person_id": "string or null — who disputed the figure, if anyone",
          "rebuttal": "string or null — how it was challenged (different number, methodology, relevance)",
          "financial_item_ref": "string or null — financial_items[] id if this is a dollar figure already captured",
          "media_anchor_seconds": "number or null — timestamp where the metric was cited"
        }
      ],
      "smart_brevity": {
        "one_big_thing": "string — thesis sentence (Part 2 merges into **Why it matters**; no separate label)",
        "why_it_matters": "string — who the item affects and how, as the record shows it (money, place, date, service); never a goal or judgement in our own voice, attribute any aim to its speaker (paired with one_big_thing in Part 2)",
        "big_picture": "string — context or trend",
        "by_the_numbers": "string or null — vote, dollars, dates; null if none",
        "whats_next": "string — next step or deadline",
        "for_it_summary": "string — who supported and why (plain language)",
        "against_it_summary": "string or null — who opposed and why; null if none"
      },
      "diagram_timeline": "string — valid Mermaid timeline (required on every decisions[] row)",
      "diagram_mindmap": "string — valid Mermaid mindmap (required on every decisions[] row)",
      "diagram_timeline_lines": "array of strings — optional helper lines",
      "diagram_mindmap_lines": "array of strings — optional helper lines"
    }
  ]
}
 
<transcript>
[INSERT TRANSCRIPT HERE]
</transcript>