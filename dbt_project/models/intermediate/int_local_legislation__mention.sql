/*
    int_local_legislation__mention: every numbered local ordinance or resolution named in a meeting source (#2827).

    GRAIN: one row per (source row, item_type, normalized number).
      openpublica  source row = one vote item (openpublica_meeting_vote); a bullet that lists several numbers gives one
                   row per number, and the item's text is cut at each number so each gets its own action and tally.
      event_bill   source row = one event_bill row (our meeting analysis), typed by leg_type, numbered by official_number.

    Left out, on purpose:
      - unnumbered mentions ("an ordinance amending chapter 5"): nothing tells two of them apart;
      - reference-only mentions: a number right after amending / repealing / replacing / pursuant to is the law being
        changed, not the item being voted on;
      - event_bill rows that aren't legislation (Motion, Contract, Article, Agenda Bill, ...).
    Counts of what was left out are in web_docs/docs/development/openpublica-votes-and-comments.md.

    A bare current year ("Resolution 2026-___", "Ordinance 2026 088" cut off) and placeholders ("26-XX") are not numbers.
    A resolution "number" like 8.4 is an agenda item number, not a resolution number, and is left out.
    Number: trimmed, upper-cased, "No." / "#" dropped, dash variants unified to "-". "2025-0038" and "2025-38" stay apart.

    Action (what happened to that number at that meeting), in order:
      the first outcome word after the number wins (adopted / failed / postponed / referred), like the vote model;
      "second reading" / "first reading" / "introduced" override an adopted outcome (an approval on a reading is not the
      adoption); with no outcome word in the number's text, the item's outcome applies.
    enacted_signal is true only when the source says signed, effective or in effect.
*/

{%- set head = "(?:ordinance|ord|resolution|res)s?\\.?\\s*(?:(?:no|number|num)\\.?)?\\s*#?\\s*" -%}
{%- set num = "[A-Za-z]{0,3}-?\\d[A-Za-z0-9]*(?:[-–—‑‐−./][A-Za-z0-9]+){0,2}" -%}
{%- set word_adopted = "\\m(approved|approves|approve|passed|passes|adopted|adopts|adopting|adopt|enacted|authorized|accepted|ratified|carried|granted|confirmed)\\M" -%}
{%- set word_failed = "\\m(denied|denies|rejected|failed|fails|defeated|voted down|vetoed|withdrawn)\\M" -%}
{%- set word_postponed = "\\m(postponed|continued|tabled|deferred|delayed)\\M" -%}
{%- set word_referred = "\\m(referred|transmitted|remanded|sent back)\\M" -%}

with

votes as (
    select
        v.openpublica_meeting_vote_id,
        v.meeting_id,
        v.outcome,
        v.yes_count,
        v.no_count,
        coalesce(v.outcome_text, v.item_label) as txt,
        v.item_label
    from {{ ref('openpublica_meeting_vote') }} v
    where coalesce(v.outcome_text, v.item_label) ~* '\m(ordinance|ord|resolution|res)s?\M'
),

-- a marker before every "Ordinance <n>" / "Resolution <n>" so each number owns the text up to the next one
marked as (
    select
        v.*,
        regexp_replace(v.txt, '(\m{{ head }}{{ num }})', chr(1) || '\1', 'gi') as marked_txt
    from votes v
),

pieces as (
    select
        m.openpublica_meeting_vote_id,
        m.meeting_id,
        m.outcome,
        m.yes_count,
        m.no_count,
        m.item_label,
        p.piece,
        p.ord,
        lag(p.piece) over (partition by m.openpublica_meeting_vote_id order by p.ord) as prev_piece
    from marked m
    cross join lateral unnest(string_to_array(m.marked_txt, chr(1))) with ordinality as p(piece, ord)
),

mentions as (
    select
        p.*,
        regexp_match(p.piece, '^(' || '{{ head }}' || ')(' || '{{ num }}' || ')', 'i') as mt
    from pieces p
    where p.ord > 1
),

parsed as (
    select
        m.openpublica_meeting_vote_id,
        m.meeting_id,
        m.outcome,
        m.yes_count,
        m.no_count,
        m.item_label,
        m.ord,
        m.piece,
        case when m.mt[1] ~* '^res' then 'resolution' else 'ordinance' end as item_type,
        upper(regexp_replace(translate(m.mt[2], '–—‑‐−', '-----'), '\s+', '', 'g')) as normalized_number,
        coalesce(right(m.prev_piece, 40), '') as prefix_tail,
        -- the law being changed, not the item voted on
        (coalesce(right(m.prev_piece, 40), '') ~* '\m(amending|amends?|repealing|repeals?|replacing|supplementing|pursuant to|revising)\s+(the\s+)?(city\s+|town\s+|county\s+|village\s+)?(code\s+)?(of\s+)?$') as is_reference
    from mentions m
    where m.mt is not null
),

-- one row per (vote item, type, number): every mention's text joined, so a label and its body read as one
merged as (
    select
        p.openpublica_meeting_vote_id,
        p.meeting_id,
        max(p.outcome)                                      as outcome,
        max(p.yes_count)                                    as yes_count,
        max(p.no_count)                                     as no_count,
        max(p.item_label)                                   as item_label,
        p.item_type,
        p.normalized_number,
        min(p.ord)                                          as ord,
        string_agg(p.piece, ' ' order by p.ord)             as piece,
        (array_agg(p.prefix_tail order by p.ord))[1]        as prefix_tail
    from parsed p
    where not p.is_reference and p.normalized_number !~ 'XX' and p.normalized_number !~ '^202[3-7]$'
      and not (p.item_type = 'resolution' and p.normalized_number ~ '^\d{1,2}\.\d{1,2}$')
    group by p.openpublica_meeting_vote_id, p.meeting_id, p.item_type, p.normalized_number
),

merged_n as (
    select m.*, count(*) over (partition by m.openpublica_meeting_vote_id) as n_in_item
    from merged m
),

classified as (
    select
        p.*,
        case when p.item_type = 'resolution' then 'resolution'
             when left(p.piece, 70) ~* '\m(rezon\w*)\M' or p.prefix_tail ~* '\mrezon\w*\s*$' then 'rezoning'
             when left(p.piece, 70) ~* '\mamend(ing|s|ed|ment|ments|atory)?\M' or p.prefix_tail ~* '\mamendment (to|of)\s*$' then 'ordinance_amendment'
             else 'ordinance' end as item_subtype,
        nullif(regexp_instr(left(p.piece, 400), '{{ word_adopted }}', 1, 1, 0, 'i'), 0) as p_adopted,
        nullif(regexp_instr(left(p.piece, 400), '{{ word_failed }}', 1, 1, 0, 'i'), 0) as p_failed,
        nullif(regexp_instr(left(p.piece, 400), '{{ word_postponed }}', 1, 1, 0, 'i'), 0) as p_postponed,
        nullif(regexp_instr(left(p.piece, 400), '{{ word_referred }}', 1, 1, 0, 'i'), 0) as p_referred,
        coalesce(
            regexp_match(left(p.piece, 400), '\((\d{1,2})\s*[-–]\s*(\d{1,2})(?:\s*[-–]\s*\d{1,2})?\)'),
            regexp_match(left(p.piece, 400), '\m(?:votes?|voted|vote of|passed|passes|approved|adopted|denied|failed|carried|unanimously)\s+(?:by\s+)?(?:a\s+)?(?:vote\s+of\s+)?(\d{1,2})\s*[-–]\s*(\d{1,2})\M', 'i')
        ) as tally
    from merged_n p
),

op_mention as (
    select
        c.*,
        case least(c.p_adopted, c.p_failed, c.p_postponed, c.p_referred)
            when c.p_adopted then 'adopted'
            when c.p_failed then 'failed'
            when c.p_postponed then 'postponed'
            when c.p_referred then 'referred'
        end as piece_outcome
    from classified c
),

op_action as (
    select
        o.*,
        case
            when o.piece_outcome = 'adopted'
                 and left(o.piece, 400) ~* '\m(all three|three|3) readings?\M|\m(third|final) (reading|passage)\M|\mfinal adoption\M' then 'adopted'
            when coalesce(o.piece_outcome, 'adopted') = 'adopted'
                 and left(o.piece, 400) ~* '\m(second|2nd) read(ing|s)?\M' then 'second_reading'
            when coalesce(o.piece_outcome, 'adopted') = 'adopted'
                 and left(o.piece, 400) ~* '\m(first|1st) read(ing|s)?\M(?! waived)' then 'first_reading'
            when coalesce(o.piece_outcome, 'adopted') = 'adopted'
                 and left(o.piece, 400) ~* '\m(introduced|introduction)\M' then 'introduced'
            when o.piece_outcome is not null then o.piece_outcome
            when o.outcome = 'approved' then 'adopted'
            when o.outcome in ('failed', 'postponed', 'referred') then o.outcome
            else 'other'
        end as action
    from op_mention o
),

op as (
    select
        'openpublica'::text                                                    as source,
        a.openpublica_meeting_vote_id                                          as source_row_id,
        a.meeting_id,
        null::integer                                                          as event_meeting_id,
        mo.meeting_date,
        mo.jurisdiction_id,
        mo.jurisdiction_name,
        mo.state_code,
        mo.state_name                                                          as state,
        a.item_type,
        a.item_subtype,
        a.normalized_number,
        -- the label when it names the item, else the text around the number ("Approved" alone says nothing)
        case when a.item_label ~* '\m(ordinance|ord|resolution|res)s?\M' and upper(a.item_label) like '%' || a.normalized_number || '%'
             then a.item_label else left(trim(a.piece), 160) end               as title,
        a.action,
        case when a.tally is not null and (a.tally[1]::int + a.tally[2]::int) between 2 and 25
             then a.tally[1]::int end                                          as yes_count,
        case when a.tally is not null and (a.tally[1]::int + a.tally[2]::int) between 2 and 25
             then a.tally[2]::int end                                          as no_count,
        left(trim(a.piece), 400)                                               as action_text,
        left(trim(a.piece), 200)                                               as status_raw,
        (a.piece ~* '\m(signed|in effect|takes effect|took effect|effective (immediately|on|upon))\M') as enacted_signal,
        mo.openpublica_url                                                     as source_url,
        'openpublica:' || a.meeting_id                                         as video_id,
        a.n_in_item,
        a.yes_count                                                            as item_yes,
        a.no_count                                                             as item_no
    from op_action a
    join {{ ref('meeting_openpublica') }} mo on mo.meeting_id = a.meeting_id
),

-- ---------------------------------------------------------------- event_bill (our meeting analysis)
em as (
    select distinct on (c1_event_id)
        c1_event_id,
        event_meeting_id,
        video_id,
        case when coalesce(nullif(meeting_date, ''), nullif(event_date, '')) ~ '^\d{4}-\d{2}-\d{2}'
             then left(coalesce(nullif(meeting_date, ''), nullif(event_date, '')), 10)::date end as meeting_date
    from {{ ref('event_meeting') }}
    where c1_event_id is not null
    order by c1_event_id, event_meeting_id
),

eb_src as (
    select
        b.event_bill_id,
        b.state_code,
        b.state,
        b.jurisdiction_name,
        lower(trim(b.leg_type))                                                as leg_type,
        b.title,
        b.status,
        upper(regexp_replace(translate(
            regexp_replace(trim(b.official_number),
                           '^(?:(?:ordinance|ord|resolution|res)s?\.?\s*)?(?:(?:no|number|num)(?:\.\s*|\s+|(?=[#\d]))\s*)?#?\s*', '', 'i'),
            '–—‑‐−', '-----'), '\s+', '', 'g'))                                 as num_raw,
        em.event_meeting_id,
        em.video_id,
        em.meeting_date,
        mbt.jurisdiction_id,
        mbt.jurisdiction_name                                                  as mbt_jurisdiction_name
    from {{ ref('event_bill') }} b
    left join em on em.c1_event_id = b.c1_event_id
    left join {{ ref('meeting_body_type') }} mbt on mbt.video_id = em.video_id
    where lower(trim(b.leg_type)) in ('resolution', 'ordinance', 'ordinance amendment', 'rezoning')
),

eb as (
    select
        'event_bill'::text                                                     as source,
        s.event_bill_id                                                        as source_row_id,
        null::text                                                             as meeting_id,
        s.event_meeting_id,
        s.meeting_date,
        s.jurisdiction_id,
        coalesce(s.mbt_jurisdiction_name, s.jurisdiction_name)                 as jurisdiction_name,
        s.state_code,
        s.state,
        case when s.leg_type = 'resolution' then 'resolution' else 'ordinance' end as item_type,
        case s.leg_type when 'resolution' then 'resolution'
                        when 'ordinance amendment' then 'ordinance_amendment'
                        when 'rezoning' then 'rezoning'
                        else 'ordinance' end                                   as item_subtype,
        s.num_raw                                                              as normalized_number,
        nullif(trim(s.title), '')                                              as title,
        case
            when s.status ~* '\m(failed|denied|rejected|defeated|withdrawn|vetoed|died)\M' then 'failed'
            when s.status ~* '\m(second|2nd) read' then 'second_reading'
            when s.status ~* '\m(third|final) read' and s.status ~* '\m(passed|approved|adopted)\M' then 'adopted'
            when s.status ~* '\m(first|1st) read' then 'first_reading'
            when s.status ~* '\m(introduced|introduction|filed)\M' then 'introduced'
            when s.status ~* '\m(adopted|approved|passed|enacted|signed|ratified|accepted|effective|in effect)\M' then 'adopted'
            when s.status ~* '\m(tabled|postponed|continued|deferred)\M' then 'postponed'
            when s.status ~* '\m(referred|in committee|committee)\M' then 'referred'
            else 'other'
        end                                                                    as action,
        null::integer                                                          as yes_count,
        null::integer                                                          as no_count,
        nullif(trim(s.status), '')                                             as action_text,
        nullif(trim(s.status), '')                                             as status_raw,
        (s.status ~* '\m(signed|in effect|effective)\M')                       as enacted_signal,
        null::text                                                             as source_url,
        s.video_id
    from eb_src s
    where s.num_raw ~ '^[A-Z]{0,3}-?[0-9][A-Z0-9]*([-./][A-Z0-9]+){0,2}$' and length(s.num_raw) <= 25 and s.num_raw !~ 'XX'
      and not (s.leg_type = 'resolution' and s.num_raw ~ '^\d{1,2}\.\d{1,2}$')
)

select
    md5(coalesce(u.jurisdiction_id, 'name:' || coalesce(u.state_code, '') || '|' || lower(trim(coalesce(u.jurisdiction_name, ''))))
        || '|' || u.item_type || '|' || u.normalized_number)                   as local_legislation_id,
    u.source,
    u.source_row_id,
    u.meeting_id,
    u.event_meeting_id,
    u.meeting_date,
    u.jurisdiction_id,
    u.jurisdiction_name,
    u.state_code,
    u.state,
    -- one key per government: our jurisdiction when known, else the state and the name
    coalesce(u.jurisdiction_id, 'name:' || coalesce(u.state_code, '') || '|' || lower(trim(coalesce(u.jurisdiction_name, '')))) as jurisdiction_key,
    u.item_type,
    u.item_subtype,
    u.normalized_number,
    initcap(u.item_type) || ' ' || u.normalized_number                         as identifier,
    u.title,
    u.action,
    u.yes_count,
    u.no_count,
    u.action_text,
    u.status_raw,
    u.enacted_signal,
    u.source_url,
    u.video_id
from (
    select
        source, source_row_id, meeting_id, event_meeting_id, meeting_date, jurisdiction_id, jurisdiction_name,
        state_code, state, item_type, item_subtype, normalized_number, title, action,
        coalesce(yes_count, case when n_in_item = 1 then item_yes end) as yes_count,
        coalesce(no_count, case when n_in_item = 1 then item_no end)   as no_count,
        action_text, status_raw, enacted_signal, source_url, video_id
    from op
    union all
    select
        source, source_row_id, meeting_id, event_meeting_id, meeting_date, jurisdiction_id, jurisdiction_name,
        state_code, state, item_type, item_subtype, normalized_number, title, action,
        yes_count, no_count, action_text, status_raw, enacted_signal, source_url, video_id
    from eb
) u
