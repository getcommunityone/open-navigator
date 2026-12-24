/*
    Jev's reading of each data center meeting (#1117, from the #1113 re-screen). Grain: one row per meeting video
    in data_center_meeting_mention that has a US state and a screen under the current Jev question version (#1772: a
    meeting with no state is on no state's map, so it is not in the nation's counts either).

    Jev is a classifier (probabilities only, no text): every lean here is an AI reading of the transcript, never a
    count of speakers. Two flags are the readings the #1113 hand checks found reliable enough to show:
      public_against                  public_lean = 'mostly_opposed' with P >= 0.7 (about 7 of 8 right);
      officials_sided_against_public  the public mostly opposed AND officials mostly supportive AND the outcome is
                                      not a moratorium or denial AND it isn't approving rules rather than a project
                                      (dc_outcome = 'approved' with P(project approved) < 0.3 doesn't count).
    "Mostly supported" and "mixed" public leans stay in public_lean for audit but are not flagged or served on maps
    (about 2 of 4 right in the hand checks).

    #1136 adds two more:
      excluded_no_item  Jev read no data center item in the meeting (dc_outcome = 'no_data_center_item': the keyword
                        hit was IT equipment, a records "data center", a passing remark), the meeting carries no
                        served public reading, AND the screen covered every matched passage of the meeting
                        (passages_covered >= the meeting's passages in data_center_meeting_mention). #1145 found the
                        screen read only the first chunk or so of each transcript, so "no item" from a partial read
                        is not trusted. #2987: a screen that read every chunk (chunks_screened >= chunk_count) read
                        every passage, so its "no item" counts; a partial read still never excludes.
      official_action   Where the public didn't comment on a data center, what officials did with the item:
                        'for'     approved, and Jev read it as a specific project (project_approved_p >= 0.3, the same
                                  cut as the disagreement rule; approving rules is not "for the project");
                        'against' a moratorium, a denial, or tabled/deferred (against or paused);
                        'none'    anything else, including discussed with no action, and every meeting where the
                                  public did comment (the public reading takes the map there) or that is excluded.

    #2904: Open Publica meetings are read too, from their sided public comments (openpublica_meeting_comment), where
    Jev has not screened the recording. A comment counts when its own words, or the vote it is linked to, say a data
    center word; officials' remarks (is_official) are left out. public_lean is the side with more comments
    (mostly_opposed / mostly_supportive; mixed on a tie) and public_lean_p is that side's share, so the same P >= 0.7
    rule as Jev's applies. It is a count of sided comments, not a model's reading; reading_source says which
    ('jev' or 'openpublica_comments'). A meeting Jev screened keeps Jev's reading; an Open Publica meeting that is also
    a YouTube recording we read is keyed by its video_id, so it counts once. Open Publica gives no official lean or
    outcome, so those are null and official_action is 'none'. A meeting with no sided public comment has no row (not
    read), never a "silent" one.
*/

{#- #1145: passages_covered arrives with the passage-aware re-screen; until the staging model has it, nothing is
    excluded. Checked at run time so this model builds before and after that column lands. -#}
{%- set screen_cols = [] -%}
{%- if execute -%}
    {%- set screen_cols = adapter.get_columns_in_relation(ref('stg_jev__transcript_screen')) | map(attribute='name') | list -%}
{%- endif -%}
{%- set has_coverage = 'passages_covered' in screen_cols -%}

with screen as (
    select *
    from {{ ref('stg_jev__transcript_screen') }}
    where is_current_question_version
),

meeting as (
    select distinct on (video_id)
        video_id, state_code, jurisdiction_id, jurisdiction_name, meeting_date
    from {{ ref('data_center_meeting_mention') }}
    -- #1772: only meetings in a US state. A recording with no state (a Canadian council, a CBC news broadcast) was in
    -- the nation's counts but on no state's map, so the nation's count was one more than the states' sum.
    where state_code is not null
    order by video_id, passage_index
),

passages as (
    select video_id, count(distinct passage_index) as passages_total
    from {{ ref('data_center_meeting_mention') }}
    group by video_id
),

youtube_keys as (
    select distinct video_id from {{ ref('data_center_meeting_mention') }} where source = 'youtube'
),

-- #3010: a recording left out as a copy, and the recording of the same meeting that is kept.
copy_of as (
    select distinct on (d.video_id) d.video_id, d.other_id
    from {{ ref('int_meeting_copy__youtube_direct') }} as d
    where d.other_id in (select video_id from youtube_keys)
      and d.video_id not in (select video_id from youtube_keys)
    order by d.video_id, d.is_shorter desc, d.other_id
),

-- #2904: sided public comments on a data center, per meeting key (the YouTube video_id when we also read that
-- recording, else 'openpublica:' || meeting_id). Officials are never counted as the public.
op_comment as (
    select
        case when mo.video_id in (select video_id from youtube_keys) then mo.video_id
             when co.other_id is not null then co.other_id
             else 'openpublica:' || c.meeting_id end                        as video_id,
        -- #4040: the side on data centers where the comment was read against the data-centers questions
        count(*) filter (where {{ openpublica_side_on_centers('c.side', 'ds') }} = 'for')     as comments_for,
        count(*) filter (where {{ openpublica_side_on_centers('c.side', 'ds') }} = 'against') as comments_against
    from {{ ref('openpublica_meeting_comment') }} as c
    inner join {{ ref('meeting_openpublica') }} as mo on mo.meeting_id = c.meeting_id
    left join copy_of as co on co.video_id = mo.video_id
    left join {{ ref('openpublica_meeting_vote') }} as v on v.openpublica_meeting_vote_id = c.openpublica_meeting_vote_id
    left join {{ ref('int_openpublica_comment__data_center_side') }} as ds
        on ds.openpublica_meeting_comment_id = c.openpublica_meeting_comment_id
    where {{ openpublica_side_on_centers('c.side', 'ds') }} in ('for', 'against')
      and not coalesce(c.is_official, false)
      and (c.comment_text ~* '{{ data_center_regex() }}' or v.outcome_text ~* '{{ data_center_regex() }}')
    group by 1
),

op_reading as (
    select
        o.video_id,
        case when o.comments_against > o.comments_for then 'mostly_opposed'
             when o.comments_for > o.comments_against then 'mostly_supportive'
             else 'mixed' end                                                 as public_lean,
        (greatest(o.comments_for, o.comments_against)::numeric
            / (o.comments_for + o.comments_against))                          as public_lean_p
    from op_comment as o
),

joined_jev as (
    select
        m.video_id,
        m.state_code,
        m.jurisdiction_id,
        m.jurisdiction_name,
        m.meeting_date,
        s.dc_public_lean        as public_lean,
        s.dc_public_lean_p      as public_lean_p,
        s.dc_official_lean      as official_lean,
        s.dc_official_lean_p    as official_lean_p,
        s.dc_outcome,
        s.dc_outcome_p,
        s.dc_project_approved_p as project_approved_p,
        s.question_version,
        s.screened_at,
        'jev'::text             as reading_source,
        {% if has_coverage -%}
        (coalesce(s.chunks_screened, 0) >= coalesce(s.chunk_count, 1)
         or coalesce(s.passages_covered, 0) >= coalesce(p.passages_total, 0)) as all_passages_screened
        {%- else -%}
        -- #2987: the screen read every chunk of the transcript, so "no item" isn't from a partial read (#1145).
        coalesce(s.chunks_screened, 0) >= coalesce(s.chunk_count, 1) as all_passages_screened
        {%- endif %}
    from meeting as m
    inner join screen as s on s.video_id = m.video_id
    left join passages as p on p.video_id = m.video_id
),

joined_op as (
    select
        m.video_id, m.state_code, m.jurisdiction_id, m.jurisdiction_name, m.meeting_date,
        r.public_lean, r.public_lean_p,
        null::text    as official_lean,
        null::numeric as official_lean_p,
        null::text    as dc_outcome,
        null::numeric as dc_outcome_p,
        null::numeric as project_approved_p,
        'openpublica_comments'::text as question_version,
        coalesce(mo.ingested_at, now()) as screened_at,
        'openpublica_comments'::text as reading_source,
        false as all_passages_screened
    from meeting as m
    inner join op_reading as r on r.video_id = m.video_id
    left join {{ ref('meeting_openpublica') }} as mo on 'openpublica:' || mo.meeting_id = m.video_id
    where not exists (select 1 from joined_jev as j where j.video_id = m.video_id)
),

joined as (
    select * from joined_jev
    union all
    select * from joined_op
),

flagged as (
    select
        joined.*,
        coalesce(public_lean = 'mostly_opposed' and coalesce(public_lean_p, 0) >= 0.7, false) as is_public_against,
        coalesce(
            public_lean = 'mostly_opposed'
            and official_lean = 'mostly_supportive'
            and coalesce(dc_outcome, '') not in ('moratorium', 'denied')
            and not (dc_outcome = 'approved' and coalesce(project_approved_p, 0) < 0.3),
            false
        ) as is_sided_against
    from joined
)

select
    video_id::text                      as video_id,
    state_code::text                    as state_code,
    jurisdiction_id::text               as jurisdiction_id,
    jurisdiction_name::text             as jurisdiction_name,
    meeting_date::date                  as meeting_date,
    public_lean::text                   as public_lean,
    public_lean_p::numeric              as public_lean_p,
    official_lean::text                 as official_lean,
    official_lean_p::numeric            as official_lean_p,
    dc_outcome::text                    as dc_outcome,
    dc_outcome_p::numeric               as dc_outcome_p,
    project_approved_p::numeric         as project_approved_p,
    is_public_against::boolean          as public_against,
    is_sided_against::boolean           as officials_sided_against_public,
    (
        coalesce(dc_outcome = 'no_data_center_item', false)
        and all_passages_screened
        and not is_public_against
        and not is_sided_against
    )::boolean                          as excluded_no_item,
    (
        case
            when public_lean is distinct from 'no_public_comment_on_data_center' then 'none'
            when dc_outcome = 'approved' and coalesce(project_approved_p, 0) >= 0.3 then 'for'
            when dc_outcome in ('moratorium', 'denied', 'tabled_or_deferred') then 'against'
            else 'none'
        end
    )::text                             as official_action,
    question_version::text              as question_version,
    screened_at::timestamptz            as screened_at,
    reading_source::text                as reading_source
from flagged
