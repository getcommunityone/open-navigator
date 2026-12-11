/*
    public.meeting_reading_vote — what the body did on each agenda item, from Pass 2 (#3076). Grain: one row per
    (video_id, item_id) with a vote entry in the meeting's latest passed read. Keep what the body decided (here) apart
    from what speakers argued (meeting_reading_side).

    result is the vote's stated result as the model gave it; derived_outcome is the code's (llm.claude.meeting_pass2.
    derive_outcome, from the vote's tally), which is the one to show. ayes, nays and abstain are the heard count, null
    when none was said. motion_by and second_by are the mover and seconder as the model gave them: a local speaker label or the name heard (officials acting in their role, public record). When the model gave two votes
    on one item, the earlier one (by transcript turn) is kept.

    PK : (video_id, item_id)
    FK : (video_id, prompt_version) -> meeting_reading; topic_id -> civicsearch_topic
*/

with latest as (
    select * from {{ ref('stg_meeting_pass2') }} where is_latest_passed
),

vote as (
    select
        l.video_id, l.prompt_version, l.transcript_id, l.outcomes, l.loaded_at,
        v.value as vote,
        l.items
    from latest as l
    cross join lateral jsonb_array_elements(l.votes) as v(value)
),

item as (
    select
        l.video_id,
        i.value ->> 'item_id'                                  as item_id,
        i.value ->> 'title'                                    as item_title,
        i.value ->> 'citation'                                 as citation,
        i.value ->> 'legislation_type'                         as legislation_type,
        split_part(i.value ->> 'topic_id', '.', 1)             as topic_slug,
        i.value ->> 'turn_id'                                  as item_turn_id
    from latest as l
    cross join lateral jsonb_array_elements(l.items) as i(value)
),

joined as (
    select
        v.video_id,
        v.prompt_version,
        v.vote ->> 'item_id'                                   as item_id,
        i.item_title,
        i.citation,
        i.legislation_type,
        t.topic_id,
        v.vote ->> 'turn_id'                                   as vote_turn_id,
        v.vote ->> 'motion_by'                                 as motion_by,
        v.vote ->> 'second_by'                                 as second_by,
        case when v.vote ->> 'ayes' ~ '^[0-9]+$' then (v.vote ->> 'ayes')::integer end    as ayes,
        case when v.vote ->> 'nays' ~ '^[0-9]+$' then (v.vote ->> 'nays')::integer end    as nays,
        case when v.vote ->> 'abstain' ~ '^[0-9]+$' then (v.vote ->> 'abstain')::integer end as abstain,
        v.vote ->> 'result'                                    as result,
        v.outcomes ->> (v.vote ->> 'item_id')                  as derived_outcome,
        tt.start_seconds                                       as vote_start_seconds,
        v.loaded_at
    from vote as v
    left join item as i on i.video_id = v.video_id and i.item_id = v.vote ->> 'item_id'
    left join {{ ref('civicsearch_topic') }} as t on t.query_id = i.topic_slug and t.source = 'curated'
    left join {{ ref('stg_meeting_pass2_turn') }} as tt
        on tt.video_id = v.video_id and tt.transcript_id = v.transcript_id and tt.turn_id = v.vote ->> 'turn_id'
),

ranked as (
    select *, row_number() over (
        partition by video_id, item_id order by vote_start_seconds nulls last, vote_turn_id
    ) as rn
    from joined
)

select
    r.video_id::text                                                       as video_id,
    r.prompt_version::text                                                 as prompt_version,
    r.item_id::text                                                        as item_id,
    r.item_title::text                                                     as item_title,
    r.citation::text                                                       as citation,
    r.legislation_type::text                                               as legislation_type,
    r.topic_id::integer                                                    as topic_id,
    r.motion_by::text                                                      as motion_by,
    r.second_by::text                                                      as second_by,
    r.ayes::integer                                                        as ayes,
    r.nays::integer                                                        as nays,
    r.abstain::integer                                                     as abstain,
    r.result::text                                                         as result,
    r.derived_outcome::text                                                as derived_outcome,
    r.vote_start_seconds::integer                                          as start_seconds,
    m.jurisdiction_id::text                                                as jurisdiction_id,
    m.state_code::text                                                     as state_code,
    m.state::text                                                          as state,
    m.video_url::text                                                      as video_url,
    r.loaded_at::timestamptz                                               as loaded_at
from ranked as r
join {{ ref('meeting_reading') }} as m on m.video_id = r.video_id and m.prompt_version = r.prompt_version
where r.rn = 1 and r.item_id is not null
