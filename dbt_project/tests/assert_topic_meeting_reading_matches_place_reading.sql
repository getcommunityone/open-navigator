-- #3036: summing gold.topic_meeting_reading across all dates (including null) must match
-- gold.topic_place_reading on every reading, side, speaker and vote count for every
-- (topic_id, proposition_slug, jurisdiction_id) where topic_meeting_reading carries rows.
with from_meetings as (
    select
        topic_id,
        proposition_slug,
        jurisdiction_id,
        count(*) filter (where is_read_on_topic)::integer                  as meetings_read,
        count(*) filter (where has_sides)::integer                         as meetings_with_sides,
        count(*) filter (where public_side = 'for')::integer               as meetings_public_for,
        count(*) filter (where public_side = 'against')::integer           as meetings_public_against,
        count(*) filter (where public_side = 'mixed')::integer             as meetings_public_mixed,
        sum(speakers_public_for)::integer                                  as speakers_public_for,
        sum(speakers_public_against)::integer                              as speakers_public_against,
        sum(speakers_official_for)::integer                                as speakers_official_for,
        sum(speakers_official_against)::integer                            as speakers_official_against,
        case when proposition_slug = 'all' then sum(votes_passed)::integer end as votes_passed,
        case when proposition_slug = 'all' then sum(votes_failed)::integer end as votes_failed
    from {{ ref('topic_meeting_reading') }}
    group by 1, 2, 3
),
from_places as (
    select
        topic_id,
        proposition_slug,
        jurisdiction_id,
        meetings_read,
        meetings_with_sides,
        meetings_public_for,
        meetings_public_against,
        meetings_public_mixed,
        speakers_public_for,
        speakers_public_against,
        speakers_official_for,
        speakers_official_against,
        votes_passed,
        votes_failed
    from {{ ref('topic_place_reading') }}
    where meetings_read > 0
       or meetings_with_sides > 0
       or coalesce(votes_passed, 0) > 0
       or coalesce(votes_failed, 0) > 0
)
select
    coalesce(m.topic_id, p.topic_id)                 as topic_id,
    coalesce(m.proposition_slug, p.proposition_slug) as proposition_slug,
    coalesce(m.jurisdiction_id, p.jurisdiction_id)   as jurisdiction_id,
    m.meetings_read                                  as meeting_read,
    p.meetings_read                                  as place_read,
    m.meetings_with_sides                            as meeting_with_sides,
    p.meetings_with_sides                            as place_with_sides,
    m.meetings_public_for                            as meeting_pub_for,
    p.meetings_public_for                            as place_pub_for,
    m.meetings_public_against                        as meeting_pub_against,
    p.meetings_public_against                        as place_pub_against,
    m.meetings_public_mixed                          as meeting_pub_mixed,
    p.meetings_public_mixed                          as place_pub_mixed,
    m.speakers_public_for                            as meeting_spk_pub_for,
    p.speakers_public_for                            as place_spk_pub_for,
    m.speakers_public_against                        as meeting_spk_pub_against,
    p.speakers_public_against                        as place_spk_pub_against,
    m.speakers_official_for                          as meeting_spk_off_for,
    p.speakers_official_for                          as place_spk_off_for,
    m.speakers_official_against                      as meeting_spk_off_against,
    p.speakers_official_against                      as place_spk_off_against,
    m.votes_passed                                   as meeting_votes_passed,
    p.votes_passed                                   as place_votes_passed,
    m.votes_failed                                   as meeting_votes_failed,
    p.votes_failed                                   as place_votes_failed
from from_meetings m
full outer join from_places p using (topic_id, proposition_slug, jurisdiction_id)
where (m.topic_id is null)
   or (p.topic_id is null)
   or (m.proposition_slug = 'all' and m.meetings_read is distinct from p.meetings_read)
   or m.meetings_with_sides is distinct from p.meetings_with_sides
   or m.meetings_public_for is distinct from p.meetings_public_for
   or m.meetings_public_against is distinct from p.meetings_public_against
   or m.meetings_public_mixed is distinct from p.meetings_public_mixed
   or m.speakers_public_for is distinct from p.speakers_public_for
   or m.speakers_public_against is distinct from p.speakers_public_against
   or m.speakers_official_for is distinct from p.speakers_official_for
   or m.speakers_official_against is distinct from p.speakers_official_against
   or m.votes_passed is distinct from p.votes_passed
   or m.votes_failed is distinct from p.votes_failed
