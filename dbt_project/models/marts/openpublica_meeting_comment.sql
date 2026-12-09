/*
    public-ready: gold.openpublica_meeting_comment — who spoke, on what, and which side, from Open Publica's
    "Public Comments & Testimony" (#2772).

    GRAIN: one row per public-comment bullet that names a speaker or a topic. Bullets saying nobody spoke, and
           catch-all bullets ("Other comments"), have no row.
    PK   : openpublica_meeting_comment_id (md5 of meeting_id and comment_index)
    FK   : meeting_id -> meeting_openpublica; openpublica_meeting_vote_id -> openpublica_meeting_vote

    Speaker (AGENTS.md privacy; parsed in int_openpublica_comment__speaker, full name kept only in the private
    bronze.bronze_openpublica_comment_speaker map, #2785): the label reads "Name (Role or Organization)"; with no usable label, the bullet may
    open with the name ("Toby Seavey of ...", "Ana Tapia (resident) expressed ..."). When the role names a public office
    or government staff, is_official is true and the name is kept; otherwise the speaker is a private person and is
    shortened to "First L.". A label that names a topic ("Bloomington Transit Service Cuts (Councilmember ...)") has
    no speaker. "(Public Comment on ...)" is not a role.

    Side, by wording only: support / in favor / urged approval -> for; oppose / against / urged denial / requested
    postponement / "does not support" -> against; both -> unclear; concerns / questions -> concerns_only; else
    unclear (left for a later Jev reading, side_method null).

    item_key is the first item / ordinance number, read as in openpublica_meeting_vote; a comment links to the vote on
    the same item_key in the same meeting. comment_text keeps Open Publica's wording (it may hold names) and is not
    served as is.
*/

with

sided as (
    select
        c.*,
        c.txt ~* '\m(oppos(e|ed|es|ing|ition)|against|urged (the )?(denial|rejection)|urged (the )?(council|board|commission) to (reject|deny|vote no|vote against)|requested (an? )?(indefinite )?(postponement|delay|denial)|asked (the )?(council|board|commission) to (deny|reject|delay|postpone|vote no)|objected|objects? to|do(es)? not support|did not support)\M' as hit_against,
        c.txt ~* '\m(support(s|ed|ing)?|in favou?r|urged (approval|adoption|passage|support)|urged (the )?(council|board|commission) to (approve|adopt|pass|support|fund)|endorsed?|backed)\M'
            and c.txt !~* '\m(do(es)? not|did not|n''t) support' as hit_for,
        c.txt ~* '\m(concerns?|concerned|worr(y|ies|ied)|questions?|questioned|cautioned)\M'          as hit_concern,
        (regexp_match(c.txt, '\m(\d{3,4}-\d{1,5}|\d{2}-\d{2,5})\M'))[1]                             as item_key
    from (
        select *, comment_text as txt, speaker_name as name_part, comment_index as bullet_index
        from {{ ref('int_openpublica_comment__speaker') }}
    ) c
),

final as (
    select
        s.openpublica_meeting_comment_id,
        s.meeting_id,
        s.bullet_index                                   as comment_index,
        case
            when not s.is_person then null
            when s.is_official then s.name_part
            else split_part(s.name_part, ' ', 1) || ' '
                 || left(regexp_replace(s.name_part, '^.* ', ''), 1) || '.'
        end                                              as speaker_display,
        s.speaker_role,
        s.is_official,
        s.item_key,
        case
            when s.hit_against and s.hit_for then 'unclear'
            when s.hit_against then 'against'
            when s.hit_for then 'for'
            when s.hit_concern then 'concerns_only'
            else 'unclear'
        end                                              as side,
        s.txt                                            as comment_text
    from sided s
)

select
    f.openpublica_meeting_comment_id::text                                as openpublica_meeting_comment_id,
    f.meeting_id::text                                                    as meeting_id,
    f.comment_index::integer                                              as comment_index,
    f.speaker_display::text                                               as speaker_display,
    f.speaker_role::text                                                  as speaker_role,
    f.is_official::boolean                                                as is_official,
    f.item_key::text                                                      as item_key,
    f.side::text                                                          as side,
    (case when f.side <> 'unclear' then 'rule' end)::text                 as side_method,
    v.openpublica_meeting_vote_id::text                                   as openpublica_meeting_vote_id,
    f.comment_text::text                                                  as comment_text
from final f
left join lateral (
    select vv.openpublica_meeting_vote_id
    from {{ ref('openpublica_meeting_vote') }} vv
    where vv.meeting_id = f.meeting_id
      and vv.item_key = f.item_key
    order by vv.vote_index
    limit 1
) v on true
where f.meeting_id in (select meeting_id from {{ ref('meeting_openpublica') }})
