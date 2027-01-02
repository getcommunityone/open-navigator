---
displayed_sidebar: developersSidebar
sidebar_position: 2
---

# Marts ERD (data dictionary)

The dbt marts, the tables the API reads from the `public` schema, drawn as data-dictionary ERDs — **one
diagram per subject area**, so each file is a normal size you can open in the IDE or in draw.io. Generated from
the marts' `schema.yml` files: every column, its `data_type` and description, the primary key, and each foreign
key, in both forms we declare them.

- **Entity view**: the area's tables with headers (name, row count, grain) and key columns only, plus a line for
  every foreign key.
- **Full view**: the same layout with every column's type and meaning.

"Governments" are the rows of the `jurisdictions` table. A "place" is a spot on the map, such as a park, a venue or an
address discussed in a meeting. (A few older table names, such as `place_nickname`, use "place" for a government.)

## Start here: how a topic fits together

Every main topic uses the same tables. A row's `topic_id` says which topic it is about, so Budget, short-term rentals and data
centers sit side by side in one table.

```mermaid
erDiagram
    civicsearch_topic ||--o{ topic_decision : "what was decided"
    civicsearch_topic ||--o{ topic_comment : "what the public said"
    civicsearch_topic ||--o{ topic_upcoming : "what is coming up"
    civicsearch_topic ||--o{ topic_question : "what is being asked"
    topic_question ||--o{ openpublica_comment_question_side : "for or against"
    topic_question ||..o{ meeting_reading_side : "for or against"
    civicsearch_topic {
        integer topic_id PK "one row per topic, such as Budget or Data centers"
    }
    topic_decision {
        text topic_decision_id PK
        integer topic_id FK
    }
    topic_comment {
        text topic_comment_id PK
        integer topic_id FK
    }
    topic_upcoming {
        text topic_upcoming_id PK
        integer topic_id FK
    }
    topic_question {
        text proposition_slug PK "one yes-or-no question"
        integer topic_id PK,FK
    }
    openpublica_comment_question_side {
        text openpublica_comment_question_side_id PK
        text proposition_slug FK "Open Publica comments"
        integer topic_id FK
    }
    meeting_reading_side {
        text meeting_reading_side_id PK
        text proposition_slug "matched, not a key"
        integer topic_id FK "meetings we read"
    }
```

**Is the model simpler yet?** Not by table count (1 January 2027). `topic_decision` and `topic_comment` are new, and no data center
table has been removed:

- **Now just a slice of the shared table:** `data_center_decision` and `data_center_comment`.
- **Repeats of a shared table, to retire next:** `data_center_meeting_lean`, `data_center_openpublica_comment`,
  `data_center_meeting_mention` and `data_center_agenda_item`. The site has to read the shared tables first.
- **Stay separate:** data center sites, jobs and the like, which no other topic has.

The plan and what is left: [Shared topic tables](../development/shared-topic-tables.md).

## Every table, by subject area

| Subject area | What's in it | Entity | Full |
|---|---|---|---|
| Governments | States, counties, cities, towns, school and special districts, and their councils and boards | [png](pathname:///img/erd/marts_governments_entity.png) · [drawio](/img/erd/marts_governments_entity.drawio) | [png](pathname:///img/erd/marts_governments_full.png) · [drawio](/img/erd/marts_governments_full.drawio) |
| Data centers | Data center sites, projects, hearings and what was said about them | [png](pathname:///img/erd/marts_data_centers_entity.png) · [drawio](/img/erd/marts_data_centers_entity.drawio) | [png](pathname:///img/erd/marts_data_centers_full.png) · [drawio](/img/erd/marts_data_centers_full.drawio) |
| Meetings | Recorded and upcoming meetings, their videos, transcripts and documents | [png](pathname:///img/erd/marts_meetings_entity.png) · [drawio](/img/erd/marts_meetings_entity.drawio) | [png](pathname:///img/erd/marts_meetings_full.png) · [drawio](/img/erd/marts_meetings_full.drawio) |
| Decisions and what was said | Votes, public comments, policy questions and clips | [png](pathname:///img/erd/marts_decisions_and_what_was_said_entity.png) · [drawio](/img/erd/marts_decisions_and_what_was_said_entity.drawio) | [png](pathname:///img/erd/marts_decisions_and_what_was_said_full.png) · [drawio](/img/erd/marts_decisions_and_what_was_said_full.drawio) |
| Topics and tags | Topics and how often they come up | [png](pathname:///img/erd/marts_topics_and_tags_entity.png) · [drawio](/img/erd/marts_topics_and_tags_entity.drawio) | [png](pathname:///img/erd/marts_topics_and_tags_full.png) · [drawio](/img/erd/marts_topics_and_tags_full.drawio) |
| Bills and elections | State bills, local laws, ballot measures and elections | [png](pathname:///img/erd/marts_bills_and_elections_entity.png) · [drawio](/img/erd/marts_bills_and_elections_entity.drawio) | [png](pathname:///img/erd/marts_bills_and_elections_full.png) · [drawio](/img/erd/marts_bills_and_elections_full.drawio) |
| People and organizations | Officials, companies, nonprofits and the matching between records | [png](pathname:///img/erd/marts_people_and_organizations_entity.png) · [drawio](/img/erd/marts_people_and_organizations_entity.drawio) | [png](pathname:///img/erd/marts_people_and_organizations_full.png) · [drawio](/img/erd/marts_people_and_organizations_full.drawio) |
| Grants and public money | Grants, federal funds, local budgets and tax rates | [png](pathname:///img/erd/marts_grants_and_public_money_entity.png) · [drawio](/img/erd/marts_grants_and_public_money_entity.drawio) | [png](pathname:///img/erd/marts_grants_and_public_money_full.png) · [drawio](/img/erd/marts_grants_and_public_money_full.drawio) |
| News and newsletters | News stories and the weekly edition | [png](pathname:///img/erd/marts_news_and_newsletters_entity.png) · [drawio](/img/erd/marts_news_and_newsletters_entity.drawio) | [png](pathname:///img/erd/marts_news_and_newsletters_full.png) · [drawio](/img/erd/marts_news_and_newsletters_full.drawio) |
| Health, help and safety | Hospitals, shelters, jobs, cameras and public safety | [png](pathname:///img/erd/marts_health_help_and_safety_entity.png) · [drawio](/img/erd/marts_health_help_and_safety_entity.drawio) | [png](pathname:///img/erd/marts_health_help_and_safety_full.png) · [drawio](/img/erd/marts_health_help_and_safety_full.drawio) |
| Places on the map | Parks, venues, Census areas and ZIP codes | [png](pathname:///img/erd/marts_places_on_the_map_entity.png) · [drawio](/img/erd/marts_places_on_the_map_entity.drawio) | [png](pathname:///img/erd/marts_places_on_the_map_full.png) · [drawio](/img/erd/marts_places_on_the_map_full.drawio) |
| Browse and reports | Counts behind the browse pages and our coverage reports | [png](pathname:///img/erd/marts_browse_and_reports_entity.png) · [drawio](/img/erd/marts_browse_and_reports_entity.drawio) | [png](pathname:///img/erd/marts_browse_and_reports_full.png) · [drawio](/img/erd/marts_browse_and_reports_full.drawio) |
| Other | Tables that fit no area yet | [png](pathname:///img/erd/marts_other_entity.png) · [drawio](/img/erd/marts_other_entity.drawio) | [png](pathname:///img/erd/marts_other_full.png) · [drawio](/img/erd/marts_other_full.drawio) |

The PNGs carry the diagram inside them, so draw.io (or diagrams.net) can open a PNG and edit it. They are stored
as normal git blobs (not LFS), so a checkout can preview them.

When a table points at one in another subject area, that other table is drawn as a small box with only its key, under
"Linked tables, drawn in full in another diagram", and the line goes to it. The other table's own diagram doesn't list
who points at it. Some real links have no line because they can't be a foreign key:
[why, and which](../development/dbt-foreign-keys-cascade-drop.md#real-links-that-cant-be-a-key).

Pass `--one-canvas` only when you need every area on one canvas for tooling; that output is too large to open in most
viewers.

## How to read it

- **Header colour**: green is an event table (one row per event or record), orange an entity table (one row per
  thing, the target of other tables' foreign keys), and blue a summary table (one row per measure or group).
  Tables are named by the entity they hold, never `dim_`/`fact_`.
- **Column names**: blue is the primary key, purple a foreign key, grey a column no key uses.
- **Lines**: right-angled, from the foreign-key row to the key row it points at. A crow's foot means many, a bar
  means one.
- **Row counts**: with `--dsn` the generator counts every mart that is built as a table in the `gold` schema
  (an exact `count(*)`) and shows `N rows` in its header. A mart that isn't built there says "rows not measured yet",
  never 0. The legend names the schema and the minute the counts were taken.
- **Subject-area totals**: each area's title shows its table count, its row total and how many of its tables have a
  primary key. The total adds up only the tables that were measured, and the title says how many that was when some
  weren't. For a measured table the key is Postgres's own (`pg_constraint`), so a model that declares a key the
  database doesn't hold shows as missing. For an unmeasured one it is the dbt declaration.
- **Views in `public`**: the API reads `public`, which holds views over `gold`. A view can't carry a primary key, so
  the keys are checked on the `gold` tables the views read.

## Regenerate

The drawer is the `erd` workspace package (`packages/erd`):

```bash
PYTHONPATH=packages/erd/src python -m erd --models dbt_project/models/marts --out web_docs/static/img/erd --name marts \
  --dsn "$OPEN_NAVIGATOR_DATABASE_URL" --schema gold --jobs 3
node packages/erd/src/erd/drawio_render.js web_docs/static/img/erd/marts_*_entity.drawio web_docs/static/img/erd/marts_*_full.drawio
```

Leave out `--dsn` to draw from the dbt declarations alone (no counts). `--dsn` needs `psycopg2`
(`pip install 'communityone-erd[db]'`). Row counts take a few minutes on a large warehouse, and so does
drawing the lines; `--jobs 3` draws three files at once.

The second command needs Node 20.15 or later and `playwright` (`npm install playwright`). It loads draw.io's viewer
from viewer.diagrams.net. Where that site is blocked, set `VIEWER=` to a local copy of `viewer-static.min.js` from the
jgraph/drawio repository. Render is 1× by default (`SCALE=2` for denser print). PNGs are capped at 3500 px on the longer side
(`MAX_SIDE=`) so they open in the IDE; open the `.drawio` for full resolution.

Subject areas are set by name prefix in `SUBJECT_AREAS` (`packages/erd/src/erd/dbt_model.py`). A new mart lands in
the first area whose prefix matches its name, or in "Other". Add a prefix there to place it.
