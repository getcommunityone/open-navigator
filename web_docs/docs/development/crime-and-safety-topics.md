---
title: Crime and safety topics
sidebar_label: Crime and safety topics
description: The nine curated crime and safety topics (#1128), the keywords each one matches, the keywords dropped for false hits, the meeting counts and the hand check behind them.
---

# Crime and safety topics

Issue #1128 adds nine curated topics to `dbt_project/seeds/curated_topics.csv` (topic_id 100007 to 100015). Like
Guns (100005), they are matched against the full transcript record with no LLM:

- `int_transcript_keyword_topic` matches each keyword with `phraseto_tsquery('english', …)` against
  `event_documents.content_tsv`. For a curated topic one keyword hit is a match.
- `topic_transcript_link` keeps one row per (topic_id, video_id) with a verbatim, highlighted passage
  (`ts_headline`), which is what the meeting tiles and `/stories/<query_id>` quote.
- `meeting_topic_link`, `browse_transcript_count` and the other `stg_civicsearch__topic+` models pick the topics up
  the same way.

Rebuild after editing the seed:

```bash
dbt seed --select curated_topics
dbt build --select stg_civicsearch__topic+
dbt run-operation publish_public_serving
```

## Two matching rules that shaped the keywords

- **Stemming.** The English stemmer folds words to a stem, so a keyword matches more than it reads. "speeding" matches
  every "speed" ("speed up"), "stabbing" matches "take a stab at it", "meth" matches mis-captioned words, and
  "batterer" matches "batter". Single words were kept only where the stem is itself specific (homicide, fentanyl,
  burglary).
- **Stop words vanish.** Words such as "is", "up", "down", "more", "no" and "and" are dropped from the phrase. "crime is
  up" becomes plain "crime" (21,693 meetings), "more police officers" becomes "police officers" (22,120), "no-kill"
  becomes "kill", and "hit and run" matches baseball box scores ("three hits, two runs").

## The topics

Meetings are distinct transcript videos whose place resolves to a state (the same rule the link model applies),
counted on the local warehouse on 2026-11-26. States counts DC as a state.

| topic_id | Name | query_id | Meetings | States |
|---|---|---|---:|---:|
| 100007 | Violent crime | `violent-crime` | 5,626 | 49 |
| 100008 | Theft and break-ins | `theft-and-break-ins` | 4,454 | 49 |
| 100009 | Drugs and overdoses | `drugs-and-overdoses` | 8,345 | 50 |
| 100010 | Traffic safety | `traffic-safety` | 14,380 | 49 |
| 100011 | Police staffing | `police-staffing` | 4,096 | 49 |
| 100012 | Youth crime | `youth-crime` | 3,121 | 48 |
| 100013 | Domestic violence | `domestic-violence` | 4,572 | 50 |
| 100014 | School safety | `school-safety` | 4,888 | 50 |
| 100015 | Fire and EMS | `fire-and-ems` | 5,386 | 51 |

### Violent crime

- **Keywords:** violent crime, homicide, homicide rate, aggravated assault, armed robbery, carjacking, crime rate,
  crime statistics, part one crimes, part 1 crimes (plural forms included).
- **Dropped:** "murder" (6 of 10 false: "screaming bloody murder", "how do we murder our house plants", mis-captions),
  "stabbing" (7 of 8 false: "take a stab at it"), "robbery" alone (mis-captions such as "seven inches on robbery"),
  "shooting" (24,157 meetings, photo and film shoots; gun topics stay in Guns), "gun violence" (already Guns), "crime
  is up" and "crime is down" (stop words reduce them to "crime").
- **Hand check:** 10 of 10 final samples on topic (police crime reports, homicide task forces, violent-crime
  priorities, a domestic-violence homicide statistic).

### Theft and break-ins

- **Keywords:** property crime, burglary, break-ins, car break-ins, vehicle break-ins, catalytic converter,
  shoplifting, retail theft, organized retail theft, auto theft, car theft, vehicle theft, motor vehicle theft,
  stolen vehicle, package theft, porch pirates, smash and grab.
- **Dropped:** "theft" alone (wage theft, identity theft), "larceny" (2 of 5 false: a name mis-captioned as "mr.
  larceny"), "vandalism" (mostly park and building upkeep rather than crime policy).
- **Hand check:** 10 of 10 final samples on topic (catalytic converter thefts, car break-ins at lots, an auto theft
  bill, burglary clearance rates).

### Drugs and overdoses

- **Keywords:** fentanyl, opioid, opioid settlement, opioid crisis, opioid epidemic, overdose, drug overdose,
  naloxone, narcan, methamphetamine, heroin, drug dealing, drug dealers, drug trafficking, needle exchange, syringe
  services.
- **Dropped:** "meth" (mis-captions: "the needs of the meth"), "substance abuse", "substance use disorder" and "drug
  addiction" (broad behavioral-health programs, not drug policy), "harm reduction" (also used for COVID protocols).
- **Hand check:** 10 of 10 final samples on topic (opioid settlement votes, Narcan saves, drug testing equipment). In
  the per-keyword checks one "fentanyl" hit was a metaphor ("frac gas is the fentanyl of fossil fuels") and one
  "heroin" hit was a mis-caption; both kept as low-rate noise.

### Traffic safety

- **Keywords:** traffic safety, traffic calming, speed camera, red light camera, speed bumps, speed humps, speed
  tables, speeders, speed limit, lower the speed limit, school zone, pedestrian safety, pedestrian deaths, pedestrian
  fatalities, traffic fatalities, traffic deaths, vision zero, reckless driving, drunk driving.
- **Dropped:** "speeding" (stems to "speed": 35,711 meetings), "crosswalk" (data "crosswalks" between plans and
  budget codes), "hit and run" (baseball), "traffic" alone.
- **Hand check:** 10 of 10 final samples on topic (speed-limit ordinances, removable speed bumps, school zones, Vision
  Zero).

### Police staffing

- **Keywords:** police budget, police department budget, police staffing, police recruitment, police vacancies,
  police overtime, police pay, police salaries, police funding, police contract, police union, police positions,
  officer recruitment, officer retention, hire more officers, defund the police, defund police, public safety budget.
- **Dropped:** "police" alone (73,585 meetings: every police report), "police chief" (12,296), "sworn officers"
  (oaths of office and fleet counts), "hiring officers" ("hired office staff": "officer" and "office" share a stem),
  "new officers" (board officers), "more police officers" (stop word), "staffing levels", "understaffed",
  "recruitment and retention" and "patrol officers" (not police-specific), "authorized strength" (1 of 5 was a land
  bank's staff).
- **Hand check:** 9 of 10 final samples on topic; one (a police union named in a dog-ordinance discussion) is
  incidental.

### Youth crime

- **Keywords:** juvenile crime, youth crime, youth violence, juvenile justice, juvenile detention, juvenile
  offenders, juvenile delinquency, juvenile court, juvenile curfew, youth curfew, curfew ordinance, gang violence,
  gang activity, teen violence, youth gangs.
- **Dropped:** "curfew" alone (COVID business curfews and mis-captions).
- **Hand check:** 10 of 10 final samples on topic (juvenile detention contracts, juvenile court budgets, youth
  violence prevention plans). Many juvenile detention hits are routine monthly report filings.

### Domestic violence

- **Keywords:** domestic violence, domestic abuse, intimate partner violence, family violence, protective order,
  domestic violence shelter, domestic violence awareness.
- **Dropped:** "batterer" (stems to "batter"), "sexual assault" (a separate and more sensitive subject, not folded in
  here).
- **Hand check:** 10 of 10 final samples on topic (awareness-month proclamations, police domestic-violence units,
  firearm restrictions for protective orders).

### School safety

- **Keywords:** school resource officer, school safety, school security, school shooting, lockdown drill, campus
  safety, school threats.
- **Dropped:** "sro" (also "single room occupancy" housing), "safe schools" (prayers and slogans), "metal detectors"
  (mostly courthouse and city hall security), "active shooter" (not school-specific).
- **Hand check:** 10 of 10 final samples on topic (SRO contracts and hiring, school safety training, campus safety
  staff).

### Fire and EMS

- **Keywords:** emergency medical services, EMS response, ambulance service, ambulance response, ambulance
  transport, new fire station, fire staffing, EMS staffing, fire response time, ISO rating.
- **Dropped:** "fire" alone ("fired", "fire up"), "fire department" (33,775: every monthly report), "fire chief",
  "fire station", "firefighters", "paramedics", "response time(s)" (IT ticket portals and police calls), "fire
  protection district" (boundary and fee housekeeping).
- **Hand check:** 10 of 10 final samples on topic (fire staffing debates, new fire station sites, ISO ratings,
  ambulance contracts, EMS week proclamations).

## Privacy

These topics are about policy and places (AGENTS.md, Privacy and data ethics). The match is on the meeting, never on
a person: no speaker is tagged with a crime, a victim status or a health condition, and the keywords name offenses
and programs, not people. Evidence passages are verbatim caption text cut by `ts_headline`, and they carry no speaker
attribution. A passage can still contain a name said aloud at the meeting (an officer being honored, a person in the
news); the passage is the public record of the meeting, as for every curated topic. No minor is named by the topic
data, and the school-safety and youth-crime keywords describe programs, not students.

## Home tiles

Since #1133 the home **Browse topics** strip builds its tiles from the topic catalog (`buildTiles` in
`web_app/src/utils/homeTopicTiles.ts`): any curated topic with linked meetings gets a live tile that opens
`/stories/<query_id>`, and a topic with no meetings gets no tile. The nine crime and safety topics take that path.
`LIVE_TOPIC_DECOR` gives each a short blurb and the `crime-and-safety` group, and `HomeTopicStrip.tsx` gives each an
icon. Grouped tiles sit together, placed at the meeting count of the group's busiest topic. The strip has no group
heading. A tile's caption is the strongest statement the topic's record supports for the page's scope; until one
loads, the tile shows its blurb.
