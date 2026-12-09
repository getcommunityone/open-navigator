/*
    #2772: Open Publica's meeting summaries, split into the bullets of two sections.

    GRAIN: one row per (meeting_id, section, bullet_index).
      section = key_outcomes   ("### Key Outcomes": item, outcome, tally, how members voted)
              | public_comment ("### Public Comments & Testimony" / "### Public Comment": speaker, item, position)

    The summary is markdown: "### " headings, top-level "- " bullets, an optional bold lead-in ("**Label**:" or
    "**Label:**"). An indented sub-bullet stays in its parent's body. Other sections are dropped.
*/

with

m as (
    select meeting_id, summary
    from {{ ref('stg_openpublica__meetings') }}
    where summary is not null
),

-- Split at each line that starts a heading; the first part (title and intro) has no heading and is dropped below.
parts as (
    select m.meeting_id, p.part, p.part_ord
    from m
    cross join lateral regexp_split_to_table(m.summary, E'\\n(?=[ ]{0,3}#{1,6}[ \\t])') with ordinality as p(part, part_ord)
),

sections as (
    select
        meeting_id,
        part_ord,
        lower(trim(regexp_replace(split_part(part, E'\n', 1), '^[\s#*]+|[\s*:]+$', '', 'g'))) as heading,
        substr(part, length(split_part(part, E'\n', 1)) + 2)                                 as section_body
    from parts
    where part ~ '^[ ]{0,3}#{1,6}[ \t]'
),

typed as (
    select
        meeting_id,
        part_ord,
        section_body,
        case
            when heading ~ '^key outcomes?\M' then 'key_outcomes'
            when heading ~ '^public comments?\M' then 'public_comment'
        end as section
    from sections
),

bullets as (
    select t.meeting_id, t.section, t.part_ord, b.txt, b.bullet_ord
    from typed t
    cross join lateral regexp_split_to_table(t.section_body, E'\\n(?=[-*][ \\t])') with ordinality as b(txt, bullet_ord)
    where t.section is not null
      and b.txt ~ '^[-*][ \t]'
),

cleaned as (
    select
        meeting_id,
        section,
        part_ord,
        bullet_ord,
        rtrim(regexp_replace(txt, '^[-*][ \t]+', ''), E' \t\n') as txt
    from bullets
)

select
    meeting_id::text                                                                        as meeting_id,
    section::text                                                                           as section,
    (row_number() over (partition by meeting_id, section order by part_ord, bullet_ord))::integer as bullet_index,
    nullif(trim(trailing ':' from trim(substring(txt from '^\*\*([^*]+)\*\*'))), '')::text  as label,
    nullif(
        case
            when txt ~ '^\*\*[^*]+\*\*' then regexp_replace(txt, '^\*\*[^*]+\*\*[ \t]*:?[ \t]*', '')
            else txt
        end,
        ''
    )::text                                                                                 as body
from cleaned
