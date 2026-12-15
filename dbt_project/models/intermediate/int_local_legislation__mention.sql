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
    A short letter+digit code (SR1, R1) is a reading or agenda label, not an item, unless the text says "No." / "Number".
    A plural list ("Ordinances 4343 and 4344") is one item per number. A trailing suffix ("2026-04.13-7B") is kept.
    Number: trimmed, upper-cased, "No." / "#" dropped, dash variants unified to "-". "2025-0038" and "2025-38" stay apart.

    Action (what happened to that number at that meeting), in order:
      the first outcome word after the number wins (adopted / failed / postponed / referred), like the vote model;
      "second reading" / "first reading" / "introduced" override an adopted outcome (an approval on a reading is not the
      adoption), unless local_legislation_final_reading says second reading is final for that state or city and the
      text is an adoption on second reading;
      with no outcome word in the number's text, the item's outcome applies.
    enacted_signal is true only when the source says signed, effective or in effect.
    The same name, state, type and number merge onto one jurisdiction_id when exactly one source knows it (#2890).
*/

{%- set head = "(?:ordinance|ord|resolution|res)s?\\.?\\s*(?:(?:no|number|num)\\.?)?\\s*#?\\s*" -%}
{%- set num = "[A-Za-z]{0,3}-?\\d[A-Za-z0-9]*(?:[-./][A-Za-z0-9]+){0,3}" -%}
{%- set on_second = "\\m(?:adopted|approved|passed)\\M(?:\\s+\\S+){0,8}\\s+on\\s+(?:the\\s+)?(?:second|2nd)\\s+read|(?:second|2nd)\\s+read(?:ing|ings)?\\s*\\)?\\s*(?:was\\s+|were\\s+|and\\s+)?(?:unanimously\\s+)?(?:adopted|approved|passed)\\M" -%}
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
        -- dash variants become "-" before the number pattern, which keeps an ASCII suffix such as -7B (#2890)
        translate(coalesce(v.outcome_text, v.item_label), '–—‑‐−', '-----') as txt,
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

parsed_one as (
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
        (coalesce(right(m.prev_piece, 40), '') ~* '\m(amending|amends?|repealing|repeals?|replacing|supplementing|pursuant to|revising)\s+(the\s+)?(city\s+|town\s+|county\s+|village\s+)?(code\s+)?(of\s+)?$') as is_reference,
        -- "Ordinance No. SR1" is a number; "ordinances SR1" is a reading label (#2890)
        (m.mt[1] ~* '\m(?:no|number|num)\M') as says_number
    from mentions m
    where m.mt is not null
),

-- a plural head ("Ordinances 4343 and 4344") owns each following number of the same shape
continuations as (
    select
        b.openpublica_meeting_vote_id,
        b.meeting_id,
        b.outcome,
        b.yes_count,
        b.no_count,
        b.item_label,
        b.ord,
        b.piece,
        b.item_type,
        upper(regexp_replace(n.num[1], '\s+', '', 'g')) as normalized_number,
        b.prefix_tail,
        b.is_reference,
        b.says_number
    from parsed_one b
    join lateral (
        select (regexp_match(
            b.piece,
            '^(?:ordinances|resolutions)\.?\s*(?:(?:no|number|num)\.?)?\s*#?\s*'
                || '{{ num }}'
                || '((?:\s*(?:,\s*(?:and\s+)?|&|\mand\M|\mor\M)\s*' || '{{ num }}' || ')+)',
            'i'
        ))[1] as rest
    ) lst on lst.rest is not null
    cross join lateral regexp_matches(lst.rest, '({{ num }})', 'gi') as n(num)
    where (n.num[1] ~ '[-./]') = (b.normalized_number ~ '[-./]')
      and upper(regexp_replace(n.num[1], '\s+', '', 'g')) <> b.normalized_number
),

parsed as (
    select * from parsed_one
    union all
    select * from continuations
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
      and not (p.normalized_number ~ '^[A-Z]{1,3}[0-9]{1,2}$' and not p.says_number)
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
        case when a.item_label ~* '\m(ordinance|ord|resolution|res)s?\M'
                  and upper(translate(a.item_label, '–—‑‐−', '-----')) like '%' || a.normalized_number || '%'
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
        (
            trim(b.official_number) ~* '\m(?:no|number|num)\M'
            or coalesce(b.title, '') ~* '\m(?:no|number|num)\.?\s*#?\s*[A-Za-z]{1,3}[0-9]{1,2}\M'
        )                                                                       as says_number,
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
    where s.num_raw ~ '^[A-Z]{0,3}-?[0-9][A-Z0-9]*([-./][A-Z0-9]+){0,3}$' and length(s.num_raw) <= 25 and s.num_raw !~ 'XX'
      and not (s.leg_type = 'resolution' and s.num_raw ~ '^\d{1,2}\.\d{1,2}$')
      and not (s.num_raw ~ '^[A-Z]{1,3}[0-9]{1,2}$' and not s.says_number)
),

united as (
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
),

-- one known jurisdiction_id for a name fills the rows that only have the name (#2890)
shared_place as (
    select
        state_code,
        lower(trim(jurisdiction_name)) as name_fold,
        item_type,
        normalized_number,
        min(jurisdiction_id) as jurisdiction_id
    from united
    where jurisdiction_id is not null
      and nullif(trim(jurisdiction_name), '') is not null
    group by 1, 2, 3, 4
    having count(distinct jurisdiction_id) = 1
),

placed as (
    select
        u.*,
        coalesce(u.jurisdiction_id, s.jurisdiction_id) as jurisdiction_id_filled
    from united u
    left join shared_place s
        on s.state_code is not distinct from u.state_code
       and s.name_fold = lower(trim(coalesce(u.jurisdiction_name, '')))
       and s.item_type = u.item_type
       and s.normalized_number = u.normalized_number
)

select
    md5(coalesce(p.jurisdiction_id_filled, 'name:' || coalesce(p.state_code, '') || '|' || lower(trim(coalesce(p.jurisdiction_name, ''))))
        || '|' || p.item_type || '|' || p.normalized_number)                   as local_legislation_id,
    p.source,
    p.source_row_id,
    p.meeting_id,
    p.event_meeting_id,
    p.meeting_date,
    p.jurisdiction_id_filled                                                   as jurisdiction_id,
    p.jurisdiction_name,
    p.state_code,
    p.state,
    -- one key per government: our jurisdiction when known, else the state and the name
    coalesce(p.jurisdiction_id_filled, 'name:' || coalesce(p.state_code, '') || '|' || lower(trim(coalesce(p.jurisdiction_name, '')))) as jurisdiction_key,
    p.item_type,
    p.item_subtype,
    p.normalized_number,
    initcap(p.item_type) || ' ' || p.normalized_number                         as identifier,
    -- drop markdown, a line-break into the next bullet, and a ")" glued to the number (#2890)
    nullif(btrim(
        case when split_part(coalesce(p.title, ''), E'\n', 1) ~ '\)\.\s*$'
             then regexp_replace(t.cleaned, '\.$', '')
             else t.cleaned end
    ), '')                                                                     as title,
    case
        when p.action = 'second_reading'
             and rule.final_reading = 'second'
             and p.action_text ~* '{{ on_second }}'
        then 'adopted'
        else p.action
    end                                                                        as action,
    p.yes_count,
    p.no_count,
    p.action_text,
    p.status_raw,
    p.enacted_signal,
    p.source_url,
    p.video_id
from placed p
cross join lateral (
    select btrim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
        regexp_replace(split_part(coalesce(p.title, ''), E'\n', 1),
            '(\m(?:ordinance|ord|resolution|res)s?\.?\s*(?:(?:no|number|num)\.?\s*)?#?\s*[A-Z0-9][A-Z0-9./-]*)\)',
            '\1', 'gi'),
        '\*\*|__', '', 'g'),
        '^\s*[-*]\s+', ''),
        '[\s*(]+$', ''),
        '\s{2,}', ' ', 'g')) as cleaned
) t
left join lateral (
    select r.final_reading
    from {{ ref('local_legislation_final_reading') }} r
    where lower(r.final_reading) = 'second'
      and (nullif(r.item_type, '') is null or r.item_type = p.item_type)
      and (
            (nullif(r.jurisdiction_id, '') is not null and r.jurisdiction_id = p.jurisdiction_id_filled)
         or (nullif(r.jurisdiction_id, '') is null and r.state_code is not distinct from p.state_code)
      )
    order by (nullif(r.jurisdiction_id, '') is not null and r.jurisdiction_id = p.jurisdiction_id_filled) desc
    limit 1
) rule on true
