-- #3294: verify no OpenPublica meeting already covered by a Claude meeting_reading is double counted
-- in topic_place_reading (for data-centers 'all', speakers_public_for + speakers_public_against must
-- equal the exact sum of Claude reads + non-overlapping OpenPublica for/against comments).
-- One person heard in two 30-minute slices counts once, as in the model (#3396).

with dc_topic as (
    select topic_id from {{ ref('civicsearch_topic') }} where query_id = 'data-centers' limit 1
),

read_meeting as (
    select
        mr.video_id,
        mr.prompt_version,
        mr.jurisdiction_id,
        coalesce(msm.meeting_date, rm_int.meeting_date) as meeting_date
    from {{ ref('meeting_reading') }} as mr
    left join {{ ref('meeting_source_map') }} as msm on msm.source_id = mr.video_id
    left join {{ ref('int_recorded_meeting') }} as rm_int on rm_int.video_id = mr.video_id
    where mr.jurisdiction_id is not null and mr.is_public_meeting is not false
),

reads_dc as (
    select
        m.jurisdiction_id,
        count(distinct (s.video_id, coalesce(s.speaker_meeting_label, s.speaker_label))) filter (where s.speaker_group = 'public' and s.side = 'for') as r_for,
        count(distinct (s.video_id, coalesce(s.speaker_meeting_label, s.speaker_label))) filter (where s.speaker_group = 'public' and s.side = 'against') as r_against
    from {{ ref('meeting_reading_side') }} as s
    join read_meeting as m on m.video_id = s.video_id and m.prompt_version = s.prompt_version
    left join {{ ref('topic_question') }} as q on q.proposition_slug = s.proposition_slug
    cross join dc_topic as dc
    where coalesce(q.topic_id, s.topic_id) = dc.topic_id
    group by 1
),

op_deduped as (
    select
        c.jurisdiction_id,
        count(*) filter (where c.side = 'for') as op_for,
        count(*) filter (where c.side = 'against') as op_against
    from {{ ref('data_center_openpublica_comment') }} as c
    join {{ ref('meeting_openpublica') }} as mo on mo.meeting_id = c.meeting_id
    where c.jurisdiction_id is not null
      and c.side in ('for', 'against')
      and not exists (
          select 1
          from read_meeting as rm
          where rm.video_id = 'openpublica:' || c.meeting_id
             or (mo.video_id is not null and rm.video_id = mo.video_id)
             or (
                 c.meeting_date is not null
                 and rm.meeting_date = c.meeting_date
                 and rm.jurisdiction_id = c.jurisdiction_id
             )
      )
    group by 1
),

expected as (
    select
        coalesce(r.jurisdiction_id, o.jurisdiction_id) as jurisdiction_id,
        coalesce(r.r_for, 0) + coalesce(o.op_for, 0) as exp_for,
        coalesce(r.r_against, 0) + coalesce(o.op_against, 0) as exp_against
    from reads_dc as r
    full outer join op_deduped as o on o.jurisdiction_id = r.jurisdiction_id
)

select
    tpr.jurisdiction_id,
    tpr.speakers_public_for,
    coalesce(e.exp_for, 0) as expected_for,
    tpr.speakers_public_against,
    coalesce(e.exp_against, 0) as expected_against
from {{ ref('topic_place_reading') }} as tpr
cross join dc_topic as dc
left join expected as e on e.jurisdiction_id = tpr.jurisdiction_id
where tpr.topic_id = dc.topic_id
  and tpr.proposition_slug = 'all'
  and (
      tpr.speakers_public_for <> coalesce(e.exp_for, 0)
      or tpr.speakers_public_against <> coalesce(e.exp_against, 0)
  )
