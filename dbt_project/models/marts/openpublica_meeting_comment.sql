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
    unclear. A comment left unclear takes Jev's reading when its probability is 0.8 or more (side_method jev,
    #2779; no_position and asked_question are Jev answers only); below that it stays unclear. #2991: a rule
    concerns_only comment that Jev reads as asked_question at 0.8 or more becomes asked_question (side_method jev).
    #2887: every Open Publica comment is from the general public-comment period, so a Jev for / against with nothing
    to take a side on is a miss (a ceasefire call, a social media complaint read as "for"). A Jev for / against
    becomes no_position (side_method jev) when the comment names no item (no item_key) and has no word-match vote
    candidate in its meeting (int_openpublica_comment__vote_candidate). Rule for / against never change.
    One exception: a comment that says a data center word names what it opposes, so a Jev against stays against. A Jev
    for there still takes no side: in a sample it was right 9 times in 30 (a yes on a data center ban reads as "for").

    item_key is the first item / ordinance number, read as in openpublica_meeting_vote; a comment links to the vote on
    the same item_key in the same meeting (vote_link_method item_key); otherwise to the word-match candidate Jev rates
    highest at 0.7 or more (vote_link_method jev, #2779). Thresholds from the 194-comment pilot, 2026-12-09. comment_text keeps Open Publica's wording (it may hold names) and is not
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
),

jev as (
    select
        openpublica_meeting_comment_id,
        side_choice,
        side_p,
        coalesce(vote_p, '{}'::jsonb) as vote_p
    from {{ source('bronze', 'bronze_openpublica_comment_jev') }}
),

linked as (
    select
        f.*,
        j.side_choice,
        j.side_p,
        x.openpublica_meeting_vote_id as exact_vote_id,
        jv.vote_id                    as jev_vote_id,
        jv.p                          as jev_vote_p,
        exists (
            select 1 from {{ ref('int_openpublica_comment__vote_candidate') }} vc
            where vc.openpublica_meeting_comment_id = f.openpublica_meeting_comment_id
        )                             as has_vote_candidate
    from final f
    left join jev j on j.openpublica_meeting_comment_id = f.openpublica_meeting_comment_id
    left join lateral (
        select vv.openpublica_meeting_vote_id
        from {{ ref('openpublica_meeting_vote') }} vv
        where vv.meeting_id = f.meeting_id
          and vv.item_key = f.item_key
        order by vv.vote_index
        limit 1
    ) x on true
    -- Jev-confirmed candidate (#2779): the vote it rates highest, at 0.7 or more, among this meeting's votes.
    left join lateral (
        select e.key as vote_id, e.value::double precision as p
        from jsonb_each_text(j.vote_p) e
        join {{ ref('openpublica_meeting_vote') }} vv
          on vv.openpublica_meeting_vote_id = e.key and vv.meeting_id = f.meeting_id
        where e.value::double precision >= 0.7
        order by e.value::double precision desc, e.key
        limit 1
    ) jv on true
)

select
    l.openpublica_meeting_comment_id::text                                as openpublica_meeting_comment_id,
    l.meeting_id::text                                                    as meeting_id,
    l.comment_index::integer                                              as comment_index,
    l.speaker_display::text                                               as speaker_display,
    l.speaker_role::text                                                  as speaker_role,
    l.is_official::boolean                                                as is_official,
    l.item_key::text                                                      as item_key,
    -- #2991: a comment the rules called concerns_only takes Jev's asked_question at P >= 0.8 (a question is not a
    -- concern); rule for / against never change.
    (case
        when l.side = 'concerns_only' and l.side_choice = 'asked_question' and l.side_p >= 0.8 then 'asked_question'
        when l.side <> 'unclear' then l.side
        -- #2887: general public comment that names no item and has no candidate vote takes no side
        when l.side_p >= 0.8 and l.side_choice in ('for', 'against')
             and l.item_key is null and not l.has_vote_candidate
             and not (l.side_choice = 'against' and l.comment_text ~* '{{ data_center_regex() }}') then 'no_position'
        when l.side_p >= 0.8 then l.side_choice
        else 'unclear'
    end)::text                                                            as side,
    (case
        when l.side = 'concerns_only' and l.side_choice = 'asked_question' and l.side_p >= 0.8 then 'jev'
        when l.side <> 'unclear' then 'rule'
        when l.side_p >= 0.8 then 'jev'
    end)::text                                                            as side_method,
    (case
        when l.side = 'unclear' and l.side_p >= 0.8 then l.side_p
        when l.side = 'concerns_only' and l.side_choice = 'asked_question' and l.side_p >= 0.8 then l.side_p
    end)::double precision                                                as side_confidence,
    coalesce(l.exact_vote_id, l.jev_vote_id)::text                        as openpublica_meeting_vote_id,
    (case
        when l.exact_vote_id is not null then 'item_key'
        when l.jev_vote_id is not null then 'jev'
    end)::text                                                            as vote_link_method,
    (case when l.exact_vote_id is null then l.jev_vote_p end)::double precision as vote_link_confidence,
    l.comment_text::text                                                  as comment_text
from linked l
where l.meeting_id in (select meeting_id from {{ ref('meeting_openpublica') }})
