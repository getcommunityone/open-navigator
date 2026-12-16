/*
    public.topic_question_contest — where a topic question is contested, from our own meeting reads (#3401).
    Grain: one row per (proposition_slug, area_level, area_id, signal).

    THREE SIGNALS (each with its meetings and the video ids behind them):
      * residents_divided: a meeting where public speakers took both sides of the question (the #3346 "Divided" rule;
        topic_place_reading's meetings_public_mixed).
      * residents_vs_decision: a meeting where the public speakers on the question leaned one way (more speakers on one
        side than the other) and the body's derived outcome on an item of the question's topic went the other way:
        residents against and the item passed, or residents for and the item failed. Pass 2 records sides per question
        and votes per item with no link between the two, so "the same item" is read as an item of the question's topic in
        the same meeting; a question's "for" is taken as for what the item does (decision, 2026-12-15, contested-
        questions.md).
      * split_vote: an item of the question's topic with at least one aye and one nay (meeting_reading_vote), in a
        meeting where the question came up (a side on it was read). A split vote in a meeting that never touched the
        question does not mark it.

    AREA: area_level 'state' (area_id = state_code) and 'jurisdiction' (area_id = jurisdiction_id, the government the
    meeting's recording is attached to, as topic_place_reading keys a place). Not 'county' yet: jurisdictions has no
    city -> county link (the maps place towns by point-in-polygon), so a county row would hold only county governments
    (dated change to the issue's contract, 2026-12-15).

    This mart only counts. The page calls a question contested in an area only when a signal has at least 3 meetings
    (CLAUDE.md "Trends Are Shares"); below that it isn't comparable. News and polls are context only and are not here.

    PK : (proposition_slug, area_level, area_id, signal)
    FK : proposition_slug -> topic_question (unique there)
*/

with side as (
    select
        s.video_id,
        s.proposition_slug,
        q.topic_id,
        s.jurisdiction_id,
        s.state_code,
        s.state,
        s.side,
        -- #3396: one person across a meeting's 30-minute slices counts once when the speaker map joined their labels
        coalesce(s.speaker_meeting_label, s.speaker_label) as speaker_label,
        s.speaker_group
    from {{ ref('meeting_reading_side') }} as s
    join {{ ref('topic_question') }} as q on q.proposition_slug = s.proposition_slug
    where s.side in ('for', 'against', 'asked_question')
),

-- one row per (meeting, question) where the question came up, with the public's lean
meeting_question as (
    select
        video_id,
        proposition_slug,
        topic_id,
        max(jurisdiction_id)                                                                      as jurisdiction_id,
        max(state_code)                                                                           as state_code,
        max(state)                                                                                as state,
        count(distinct speaker_label) filter (where side = 'for' and speaker_group = 'public')     as public_for,
        count(distinct speaker_label) filter (where side = 'against' and speaker_group = 'public') as public_against
    from side
    group by video_id, proposition_slug, topic_id
),

vote as (
    select video_id, item_id, topic_id, derived_outcome, ayes, nays
    from {{ ref('meeting_reading_vote') }}
    where topic_id is not null
),

signal_rows as (
    -- residents divided: public speakers on both sides
    select mq.proposition_slug, mq.video_id, mq.jurisdiction_id, mq.state_code, mq.state,
           'residents_divided'::text as signal, 0 as items
    from meeting_question as mq
    where mq.public_for > 0 and mq.public_against > 0

    union all

    -- residents against the decision: the public's lean is opposite the item's derived outcome
    select mq.proposition_slug, mq.video_id, mq.jurisdiction_id, mq.state_code, mq.state,
           'residents_vs_decision'::text as signal,
           count(distinct v.item_id)::integer as items
    from meeting_question as mq
    join vote as v on v.video_id = mq.video_id and v.topic_id = mq.topic_id
    where (mq.public_against > mq.public_for and v.derived_outcome = 'passed')
       or (mq.public_for > mq.public_against and v.derived_outcome = 'failed')
    group by mq.proposition_slug, mq.video_id, mq.jurisdiction_id, mq.state_code, mq.state

    union all

    -- split vote: ayes and nays both recorded on an item of the topic, in a meeting where the question came up
    select mq.proposition_slug, mq.video_id, mq.jurisdiction_id, mq.state_code, mq.state,
           'split_vote'::text as signal,
           count(distinct v.item_id)::integer as items
    from meeting_question as mq
    join vote as v on v.video_id = mq.video_id and v.topic_id = mq.topic_id
    where coalesce(v.nays, 0) > 0 and coalesce(v.ayes, 0) > 0
    group by mq.proposition_slug, mq.video_id, mq.jurisdiction_id, mq.state_code, mq.state
),

by_area as (
    select proposition_slug, 'state'::text as area_level, state_code as area_id, state_code, state, signal, video_id, items
    from signal_rows
    where state_code is not null

    union all

    select proposition_slug, 'jurisdiction'::text, jurisdiction_id::text, state_code, state, signal, video_id, items
    from signal_rows
    where jurisdiction_id is not null
)

select
    proposition_slug::text                                   as proposition_slug,
    area_level::text                                         as area_level,
    area_id::text                                            as area_id,
    -- one (state_code, state) pair per row, taken together, so the code and the name never disagree
    (array_agg(state_code order by state_code nulls last, state))[1]::text as state_code,
    (array_agg(state order by state_code nulls last, state))[1]::text      as state,
    signal::text                                             as signal,
    count(distinct video_id)::integer                        as meetings,
    sum(items)::integer                                      as items,
    array_agg(distinct video_id order by video_id)::text[]   as video_ids
from by_area
group by proposition_slug, area_level, area_id, signal
