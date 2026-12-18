/*
    int_openpublica_comment__data_center_side (#4040): an Open Publica comment's side ON DATA CENTERS, from the
    data-centers questions Claude read it against (llm.claude.openpublica_question_side, stored in
    bronze.bronze_openpublica_comment_question_side). openpublica_meeting_comment.side is the side on the agenda item,
    and on a ban, pause or limit a yes there is against data centers, so the marts count this side where it exists.

    GRAIN: one row per openpublica_meeting_comment_id read on at least one data-centers question (newest prompt
    version per question).
    PK : openpublica_meeting_comment_id

    side_on_centers, over the comment's data-centers questions (approve the project, allow it here, the incentive),
    where every question's "for" means for the data center:
      * 'for'     when at least one answer is for and none is against or mixed;
      * 'against' when at least one answer is against and none is for or mixed;
      * null      otherwise (both sides, mixed, all none), or when the speaker isn't a resident.
    The reader drops a "for" whose own words back a ban, pause or limit (#4072), so a yes on a ban is never 'for'.

    Privacy (AGENTS.md): no speaker, no comment text and no evidence here.
*/

with answer as (
    select
        b.openpublica_meeting_comment_id,
        b.proposition_slug,
        b.speaker_kind,
        b.side,
        row_number() over (
            partition by b.openpublica_meeting_comment_id, b.proposition_slug
            order by b.classified_at desc, b.prompt_version desc
        ) as rn
    from {{ source('bronze', 'bronze_openpublica_comment_question_side') }} as b
    where b.proposition_slug like 'data-centers.%'
),

per_comment as (
    select
        openpublica_meeting_comment_id,
        count(*)                                                        as questions_read,
        bool_or(speaker_kind is distinct from 'resident')               as any_not_resident,
        count(*) filter (where side = 'for')                            as n_for,
        count(*) filter (where side = 'against')                        as n_against,
        count(*) filter (where side = 'mixed')                          as n_mixed
    from answer
    where rn = 1
    group by openpublica_meeting_comment_id
)

select
    openpublica_meeting_comment_id::text                                as openpublica_meeting_comment_id,
    (case
        when any_not_resident then null
        when n_for > 0 and n_against = 0 and n_mixed = 0 then 'for'
        when n_against > 0 and n_for = 0 and n_mixed = 0 then 'against'
    end)::text                                                          as side_on_centers,
    questions_read::integer                                             as questions_read
from per_comment
