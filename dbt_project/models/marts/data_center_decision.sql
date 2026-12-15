{{ config(materialized='table', tags=['marts', 'data_centers', 'serving']) }}

/*
    Every decision a local meeting took on a data center item, contested or not (#933).
    Grain: one row per decision: an event_decision (contested, debated) or an
    event_uncontested_item (taken up without debate: consent agenda, routine approval).

    A decision is about a data center when its headline (or, for a contested decision, its
    decision_statement) says a data center word (data_center_regex), the same test as
    data_center_meeting_position and int_data_center__public_comment. Moratoria and ordinances
    often pass on the consent agenda, so leaving out uncontested items hid the most decisive
    actions (#932 found 11 of them).

    VOTES: a contested decision's tally is used only when both yes and no parse as whole numbers
    (the rule data_center_meeting_position applies); otherwise votes_for / votes_against are null.
    An uncontested item's vote is text as said ("voice vote", "5-0") in vote_text, never parsed
    into numbers. Nothing is filled in when the record doesn't say.
    SAME ACTION, TWO LISTS: the analysis sometimes lists one action both as a debated decision and as
    an uncontested item (Wayne County: D001 "Data Center Ordinance Approved" 5-0 and U007 "Approve
    Data Center Ordinance" 5-0). An uncontested row is dropped when a debated data center decision
    in the same meeting reads like it: pg_trgm word_similarity of either headline against the other's
    headline + outcome >= 0.4. Measured on the 3 debated/uncontested pairs that shared a meeting
    (25 Nov 2026): the 2 that were one action scored 0.44-1.00, the 1 that was two actions scored
    0.18-0.30. A small sample: re-check the threshold as the table grows.
    PREFERRED: both parts read only the recording's preferred analysis. event_decision.analysis_id
    is the stable meeting id (#2691), so the preferred bronze analysis is mapped through
    int_event_meeting_key (#2695). event_decision is append-only and still holds superseded analyses.
    KEYS: PK data_center_decision_id = the source row's own id (event_decision_id or
    event_uncontested_item_id; both are md5 of analysis id and item id, so they can't collide
    with each other's item ids D001 / U001). FK event_meeting_id -> event_meeting.
    VOTE SIDE (#1290): which way a recorded vote went for the data center, so a stance headline can be checked
    against the votes. Only when the tally records both a yes and a no count; null otherwise (and on a tie). A motion
    to pause, ban or prohibit (moratorium, ban, prohibit, pause in the headline) that passes is 'against', and one
    that fails is 'for', unless it lifts, ends, rescinds, repeals or rejects the pause (then the sign flips); an
    outcome of denied / rejected is 'against'; a motion to deny in the headline is 'against' when it passes and 'for'
    when it fails; any other motion (approve, rezone, adopt rules, delay) that passes is 'for', and one that fails is
    'against'. A keyword reading of the item's own words, not a model's:
    web_docs/docs/development/story-vote-direction-and-phone-fit.md.
    Design: web_docs/docs/development/data-center-who-spoke-up.md
*/

{%- set dc_regex = data_center_regex() %}
{%- set whole_number = "'^[0-9]+(\\.0+)?$'" %}

with preferred as (
    -- The preferred bronze analysis's meeting, through the video (#2695).
    select distinct k.event_meeting_id
    from {{ ref('int_preferred_event_analysis') }} as p
    inner join {{ ref('int_event_meeting_key') }} as k
        on k.analysis_source_id = p.analysis_id
),

meetings as (
    select event_meeting_id, video_id, meeting_date, event_date, jurisdiction_name, state_code, state
    from (
        select
            *,
            row_number() over (partition by event_meeting_id order by extracted_at desc) as _rn
        from {{ ref('event_meeting') }}
    ) as m
    where _rn = 1
),

contested as (
    select
        d.event_decision_id                                         as data_center_decision_id,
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
            event_decision_id, analysis_id, decision_id, headline, decision_statement, outcome, vote_tally
        from {{ ref('event_decision') }}
        order by event_decision_id, extracted_at desc
    ) as d
    inner join preferred as pa on pa.event_meeting_id = d.analysis_id
    where coalesce(d.headline, '') || ' ' || coalesce(d.decision_statement, '') ~* '{{ dc_regex }}'
),

uncontested as (
    select
        u.event_uncontested_item_id                                 as data_center_decision_id,
        u.event_meeting_id,
        false                                                       as contested,
        u.item_id,
        u.headline,
        u.outcome,
        null::integer                                               as votes_for,
        null::integer                                               as votes_against,
        u.vote                                                      as vote_text
    from {{ ref('event_uncontested_item') }} as u
    where coalesce(u.headline, '') ~* '{{ dc_regex }}'
      and not exists (
          select 1
          from contested as c
          where c.event_meeting_id = u.event_meeting_id
            and greatest(
                word_similarity(coalesce(u.headline, ''), coalesce(c.headline, '') || ' ' || coalesce(c.outcome, '')),
                word_similarity(coalesce(c.headline, ''), coalesce(u.headline, '') || ' ' || coalesce(u.outcome, ''))
            ) >= 0.4
      )
),

decisions as (
    select * from contested
    union all
    select * from uncontested
),

yt_rows as (
select
    d.data_center_decision_id::text                             as data_center_decision_id,
    d.event_meeting_id::integer                                 as event_meeting_id,
    d.contested::boolean                                        as contested,
    d.item_id::text                                             as item_id,
    d.headline::text                                            as headline,
    d.outcome::text                                             as outcome,
    d.votes_for::integer                                        as votes_for,
    d.votes_against::integer                                    as votes_against,
    d.vote_text::text                                           as vote_text,
    (case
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
    case when d.contested then '/decisions/' || d.data_center_decision_id end::text as decision_url,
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

-- #2904: Open Publica recorded votes on a data center item (int_data_center_openpublica__vote). contested = at least
-- one no vote on the record. No detail page (decision_url null) and no event_meeting; the meeting key is video_id.
op_rows as (
    select
        v.openpublica_meeting_vote_id::text                     as data_center_decision_id,
        null::integer                                           as event_meeting_id,
        (coalesce(v.votes_against, 0) > 0)::boolean             as contested,
        v.openpublica_meeting_vote_id::text                     as item_id,
        v.item_label::text                                      as headline,
        v.outcome::text                                         as outcome,
        v.votes_for::integer                                    as votes_for,
        v.votes_against::integer                                as votes_against,
        null::text                                              as vote_text,
        (case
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
        v.meeting_date::date                                    as meeting_date,
        v.jurisdiction_name::text                               as jurisdiction_name,
        v.state_code::text                                      as state_code,
        ({{ state_code_to_name('v.state_code') }})::text        as state,
        v.meeting_key::text                                     as video_id,
        v.video_url::text                                       as video_url,
        null::text                                              as decision_url,
        'openpublica'::text                                     as source,
        v.meeting_id::text                                      as meeting_id
    from {{ ref('int_data_center_openpublica__vote') }} as v
)

select * from yt_rows
union all
select * from op_rows
