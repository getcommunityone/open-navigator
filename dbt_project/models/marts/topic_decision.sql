{{ config(materialized='table', tags=['marts', 'topics', 'serving']) }}

/*
    Every decision a local meeting took on a curated topic (#6040, part of #6033).
    Grain: one row per (topic, decision). A decision on two topics is two rows, so never add topics up.
    PK topic_decision_id. FK topic_id -> civicsearch_topic, event_meeting_id -> event_meeting, meeting_id ->
    meeting_openpublica.

    SOURCES: event_decision (debated) and event_uncontested_item (taken up without debate) from our own reading of a
    recording, and openpublica_meeting_vote (votes Open Publica records). Only a recording's preferred analysis counts
    (#2691, #2695).

    WHICH TOPIC: the headline must name the topic with one of its curated_topics keywords, the same word-bounded pattern as
    topic_openpublica_comment. A statement or a public comment that mentions a topic in passing doesn't count (#945).
    is_topic_decision leaves out items only noted, discussed or announced.

    DATA CENTERS (topic 100001) keep the rules they have had since #933: is_data_center_decision for our own readings,
    int_data_center_openpublica__vote for Open Publica (which also takes a vote linked to a data center comment), and
    vote_side. data_center_decision is this table's data center rows, so the two always agree.

    COUNTED ONCE:
      * An uncontested item that reads like a debated decision on the same topic in the same meeting is dropped: pg_trgm
        word_similarity of either headline against the other's headline + outcome >= 0.4 (#933; measured on data centers
        on 25 Nov 2026, a small sample).
      * An Open Publica meeting whose recording we read ourselves keeps only our own decisions.
    LEFT OUT for every topic but data centers: school board recordings (#3011) and recordings that aren't a meeting (#3009).

    VOTES: votes_for / votes_against only when both counts are on the record; otherwise null, never 0. An uncontested item's
    vote stays as said in vote_text.
    VOTE SIDE (#1290): data centers only, null for every other topic, because which way a vote went needs a rule per topic.
    A passed motion to pause, ban or prohibit, or a denial, is 'against'; any other passed motion is 'for'; a failed one is
    the opposite. A keyword reading of the item's own words: web_docs/docs/development/story-vote-direction-and-phone-fit.md.
    Design: web_docs/docs/development/shared-topic-tables.md
*/

{%- set whole_number = "'^[0-9]+(\\.0+)?$'" %}
{%- set data_centers = 100001 %}

with keywords as materialized (
    select distinct
        topic_id::int                                       as topic_id,
        lower(btrim(kw))                                    as keyword,
        substring(lower(btrim(kw)) from '\w+')              as first_word
    from {{ ref('curated_topics') }}
    cross join lateral unnest(string_to_array(keywords, '|')) as kw
    where btrim(kw) <> ''
      and topic_id::int <> {{ data_centers }}
),

topics as materialized (
    select
        topic_id,
        '\y(' || string_agg(regexp_replace(keyword, '([.^$*+?()\[\]{}|\\-])', '\\\1', 'g'), '|') || ')\y' as pattern
    from keywords
    group by topic_id
),

-- SPEED: testing 219,000 headlines against 67 patterns took over 2 minutes. So look up the headlines that hold a keyword's
-- first word and its letters (the *_maybe steps), then run the topic's pattern on those only. Same matches: compared on
-- 25,000 Open Publica votes, 2,193 both ways. The lateral keeps one topic at a time, because Postgres remembers only 32
-- compiled patterns.
preferred as (
    -- The preferred bronze analysis's meeting, through the video (#2695).
    select distinct k.event_meeting_id
    from {{ ref('int_preferred_event_analysis') }} as p
    inner join {{ ref('int_event_meeting_key') }} as k
        on k.analysis_source_id = p.analysis_id
),

meetings as materialized (
    -- each meeting's latest row. distinct on, not row_number: Postgres then expects 7,800 rows, not 38, and joins them by hash
    select distinct on (event_meeting_id)
        event_meeting_id, video_id, meeting_date, event_date, jurisdiction_name, state_code, state
    from {{ ref('event_meeting') }}
    order by event_meeting_id, extracted_at desc
),

items as (
    select
        d.event_decision_id                                         as decision_id,
        d.analysis_id                                               as event_meeting_id,
        true                                                        as contested,
        d.decision_id                                               as item_id,
        d.headline,
        d.outcome,
        case when (d.vote_tally ->> 'yes') ~ {{ whole_number }} and (d.vote_tally ->> 'no') ~ {{ whole_number }}
             then (d.vote_tally ->> 'yes')::numeric::integer end    as votes_for,
        case when (d.vote_tally ->> 'yes') ~ {{ whole_number }} and (d.vote_tally ->> 'no') ~ {{ whole_number }}
             then (d.vote_tally ->> 'no')::numeric::integer end     as votes_against,
        null::text                                                  as vote_text
    from (
        select distinct on (event_decision_id)
            event_decision_id, analysis_id, decision_id, headline, outcome, vote_tally
        from {{ ref('event_decision') }}
        order by event_decision_id, extracted_at desc
    ) as d
    inner join preferred as pa on pa.event_meeting_id = d.analysis_id
    union all
    select
        u.event_uncontested_item_id,
        u.event_meeting_id,
        false,
        u.item_id,
        u.headline,
        u.outcome,
        null::integer,
        null::integer,
        u.vote
    from {{ ref('event_uncontested_item') }} as u
),

items_maybe as materialized (
    select distinct k.topic_id, i.*
    from items as i
    cross join lateral string_to_table(regexp_replace(lower(i.headline), '\W+', ' ', 'g'), ' ') as w(word)
    inner join keywords as k on k.first_word = w.word and strpos(lower(i.headline), k.keyword) > 0
),

on_topic as materialized (
    select {{ data_centers }} as topic_id, i.*
    from items as i
    where {{ is_data_center_decision('i.headline', 'i.outcome') }}
    union all
    select i.*
    from topics as t
    cross join lateral (
        select * from items_maybe as c where c.topic_id = t.topic_id and lower(c.headline) ~ t.pattern offset 0
    ) as i
    inner join meetings as m on m.event_meeting_id = i.event_meeting_id
    where {{ is_topic_decision('i.headline', 'i.outcome') }}
      and not exists (select 1 from {{ ref('int_school_board_recording') }} as sb where sb.video_id = m.video_id)
      and not exists (select 1 from {{ ref('int_not_a_meeting_recording') }} as nm where nm.video_id = m.video_id)
),

same_action as materialized (
    -- uncontested items that read like a debated decision on the same topic in the same meeting
    select distinct u.topic_id, u.decision_id
    from on_topic as u
    inner join on_topic as c
        on c.topic_id = u.topic_id
       and c.event_meeting_id = u.event_meeting_id
    where not u.contested
      and c.contested
      and greatest(
            word_similarity(coalesce(u.headline, ''), coalesce(c.headline, '') || ' ' || coalesce(c.outcome, '')),
            word_similarity(coalesce(c.headline, ''), coalesce(u.headline, '') || ' ' || coalesce(u.outcome, ''))
          ) >= 0.4
),

decisions as (
    select o.*
    from on_topic as o
    left join same_action as s
        on s.topic_id = o.topic_id
       and s.decision_id = o.decision_id
    where s.decision_id is null
),

yt_rows as (
select
    md5(d.topic_id::text || '|' || d.decision_id)::text         as topic_decision_id,
    d.topic_id::integer                                         as topic_id,
    d.decision_id::text                                         as decision_id,
    d.event_meeting_id::integer                                 as event_meeting_id,
    d.contested::boolean                                        as contested,
    d.item_id::text                                             as item_id,
    d.headline::text                                            as headline,
    d.outcome::text                                             as outcome,
    d.votes_for::integer                                        as votes_for,
    d.votes_against::integer                                    as votes_against,
    d.vote_text::text                                           as vote_text,
    (case
        when d.topic_id <> {{ data_centers }} then null
        when d.votes_for is null or d.votes_against is null or d.votes_for = d.votes_against then null
        -- lifting, ending or rejecting a pause or ban lets data centers proceed: the sign flips
        when coalesce(d.headline, '') ~* '(moratori|\mban(s|ned|ning)?\M|prohibit|\mpause)'
             and coalesce(d.headline, '') ~* '(\mlift|\mend(s|ed|ing)?\M|rescind|repeal|terminat|reject)'
            then case when d.votes_for > d.votes_against then 'for' else 'against' end
        when coalesce(d.headline, '') ~* '(moratori|\mban(s|ned|ning)?\M|prohibit|\mpause)'
            then case when d.votes_for > d.votes_against then 'against' else 'for' end
        -- the outcome says it was denied: the result went against the data center
        when coalesce(d.outcome, '') ~* '(\mden(y|ies|ied)\M|reject)'
            then 'against'
        -- a motion to deny (in the headline): passing denies it, failing lets it proceed
        when coalesce(d.headline, '') ~* '(\mden(y|ies|ied)\M|reject)'
            then case when d.votes_for > d.votes_against then 'against' else 'for' end
        when d.votes_for > d.votes_against then 'for'
        else 'against'
    end)::text                                                  as vote_side,
    -- a date later than the load date is a wrong source date (#472): unknown is better than wrong
    (case when x.meeting_day > current_date then null else x.meeting_day end)::date as meeting_date,
    m.jurisdiction_name::text                                   as jurisdiction_name,
    m.state_code::text                                          as state_code,
    m.state::text                                               as state,
    m.video_id::text                                            as video_id,
    case when m.video_id is not null
         then 'https://www.youtube.com/watch?v=' || m.video_id end::text as video_url,
    -- only contested decisions have a detail page (/decisions/:id reads event_decision)
    case when d.contested then '/decisions/' || d.decision_id end::text as decision_url,
    'youtube'::text                                             as source,
    null::text                                                  as meeting_id
from decisions as d
inner join meetings as m on m.event_meeting_id = d.event_meeting_id
cross join lateral (
    select coalesce(
        case when m.meeting_date ~ '^\d{4}-\d{2}-\d{2}$' then m.meeting_date::date end,
        case when m.event_date ~ '^\d{4}-\d{2}-\d{2}$' then m.event_date::date end
    ) as meeting_day
) as x
),

-- #2904: Open Publica's recorded votes. contested = at least one no vote on the record. No detail page (decision_url null)
-- and no event_meeting; the meeting key is video_id.
op_maybe as materialized (
    select distinct k.topic_id, v.openpublica_meeting_vote_id, v.meeting_id, v.item_label, v.outcome, v.yes_count, v.no_count
    from {{ ref('openpublica_meeting_vote') }} as v
    cross join lateral string_to_table(regexp_replace(lower(v.item_label), '\W+', ' ', 'g'), ' ') as w(word)
    inner join keywords as k on k.first_word = w.word and strpos(lower(v.item_label), k.keyword) > 0
),

op_votes as (
    select
        {{ data_centers }} as topic_id, openpublica_meeting_vote_id, meeting_id, meeting_key, item_label, outcome, votes_for,
        votes_against, meeting_date, jurisdiction_name, state_code, video_url
    from {{ ref('int_data_center_openpublica__vote') }}
    union all
    select
        v.topic_id,
        v.openpublica_meeting_vote_id::text,
        v.meeting_id::text,
        ('openpublica:' || v.meeting_id)::text,
        v.item_label::text,
        v.outcome::text,
        (case when v.yes_count is not null and v.no_count is not null then v.yes_count end)::integer,
        (case when v.yes_count is not null and v.no_count is not null then v.no_count end)::integer,
        mo.meeting_date::date,
        mo.jurisdiction_name::text,
        mo.state_code::text,
        coalesce(nullif(trim(mo.video_url), ''), nullif(trim(mo.openpublica_url), ''))::text
    from topics as t
    cross join lateral (
        select * from op_maybe as c where c.topic_id = t.topic_id and lower(c.item_label) ~ t.pattern offset 0
    ) as v
    inner join {{ ref('meeting_openpublica') }} as mo on mo.meeting_id = v.meeting_id
    where mo.state_code is not null
      and {{ is_topic_decision('v.item_label', 'v.outcome') }}
      and not exists (
          select 1 from meetings as m
          inner join preferred as pa on pa.event_meeting_id = m.event_meeting_id
          where m.video_id = mo.video_id
      )
      -- two checks, not one with "or": each can use the index
      and not exists (select 1 from {{ ref('int_school_board_recording') }} as sb where sb.video_id = 'openpublica:' || v.meeting_id)
      and not exists (select 1 from {{ ref('int_school_board_recording') }} as sb where sb.video_id = mo.video_id)
      and not exists (select 1 from {{ ref('int_not_a_meeting_recording') }} as nm where nm.video_id = mo.video_id)
),

op_rows as (
    select
        md5(v.topic_id::text || '|' || v.openpublica_meeting_vote_id)::text as topic_decision_id,
        v.topic_id::integer                                     as topic_id,
        v.openpublica_meeting_vote_id::text                     as decision_id,
        null::integer                                           as event_meeting_id,
        (coalesce(v.votes_against, 0) > 0)::boolean             as contested,
        v.openpublica_meeting_vote_id::text                     as item_id,
        v.item_label::text                                      as headline,
        v.outcome::text                                         as outcome,
        v.votes_for::integer                                    as votes_for,
        v.votes_against::integer                                as votes_against,
        null::text                                              as vote_text,
        (case
            when v.topic_id <> {{ data_centers }} then null
            when v.votes_for is null or v.votes_against is null or v.votes_for = v.votes_against then null
            when coalesce(v.item_label, '') ~* '(moratori|\mban(s|ned|ning)?\M|prohibit|\mpause)'
                 and coalesce(v.item_label, '') ~* '(\mlift|\mend(s|ed|ing)?\M|rescind|repeal|terminat|reject)'
                then case when v.votes_for > v.votes_against then 'for' else 'against' end
            when coalesce(v.item_label, '') ~* '(moratori|\mban(s|ned|ning)?\M|prohibit|\mpause)'
                then case when v.votes_for > v.votes_against then 'against' else 'for' end
            -- Open Publica's outcome says the item failed (a denial): the result went against the data center
            when v.outcome = 'failed' then 'against'
            when v.votes_for > v.votes_against then 'for'
            else 'against'
        end)::text                                              as vote_side,
        -- a date later than the load date is a wrong source date (#472); data centers keep the source's date as before
        (case when v.topic_id <> {{ data_centers }} and v.meeting_date > current_date then null
              else v.meeting_date end)::date                    as meeting_date,
        v.jurisdiction_name::text                               as jurisdiction_name,
        v.state_code::text                                      as state_code,
        ({{ state_code_to_name('v.state_code') }})::text        as state,
        v.meeting_key::text                                     as video_id,
        v.video_url::text                                       as video_url,
        null::text                                              as decision_url,
        'openpublica'::text                                     as source,
        v.meeting_id::text                                      as meeting_id
    from op_votes as v
)

select * from yt_rows
union all
select * from op_rows
