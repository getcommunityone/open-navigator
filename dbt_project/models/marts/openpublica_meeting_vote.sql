/*
    public-ready: gold.openpublica_meeting_vote — votes written in Open Publica's "Key Outcomes" (#2772).

    GRAIN: one row per Key Outcomes bullet that records an action (approved / failed / postponed / referred).
    PK   : openpublica_meeting_vote_id (md5 of meeting_id and vote_index)
    FK   : meeting_id -> meeting_openpublica

    Rules (all on the bullet's label + body):
      outcome   the FIRST outcome word in the text wins, so "adopted 3-1 after the continuation motion failed" is
                approved and "Denied: ... variances" is failed. The verb of a motion is what was asked, not what happened,
                so it is passed over: "A motion to approve ... failed 3-2" is failed (#5821). It counts only when the text
                gives no other result. A bullet saying no vote or action was taken has no row.
      tally     a pair of counts in a parenthesis ("(7-0)") or after a vote word ("passed 5-1", "voted 5-1"), each
                0-25 and summing to 2-25. Item numbers ("25-01", "2026-39") are never read as a tally.
      item_key  the first item / ordinance number: 3-4 digits then a dash ("2026-39", "009-2024") or 2 digits then
                2+ digits ("25-01", "R-25-117" -> "25-117"). Used to link public comments to the vote.
      members   the name or list of names ("Barnes and Doumbouya", "Commissioners Baldin, Lincas, Joseph") before
                "opposed" / "dissenting" / "voting no", and before "recused" / "abstained", each with an optional
                title (Councilmember, Mayor, Commissioners, ...), split into one entry per name.

    Open Publica's summaries are AI-written ("can contain errors; the official record is authoritative"). outcome_text
    keeps their wording for checking and is not served as is; each row links to the meeting.
*/

{%- set title_re = "(?:(?:Vice |Deputy |Pro Tem )?(?:Mayor|Council ?(?:members?|m[ae]n|wom[ae]n|ors?|lors?)|Commissioners?|Alder(?:m[ae]n|wom[ae]n|persons?)?|Supervisors?|Trustees?|Selectm[ae]n|Directors?|Chair(?:man|woman)?)\\.? )?" -%}
{%- set name_re = "[A-Z][a-zA-Z''.-]+(?: [A-Z][a-zA-Z''.-]+)?" -%}
{%- set list_re = "(" ~ title_re ~ name_re ~ "(?:(?:,? and |, | ?& )" ~ title_re ~ name_re ~ ")*)" -%}
{%- set split_re = "(?:,? and |, | ?& )" -%}

with

b as (
    select
        meeting_id,
        bullet_index,
        label,
        body,
        trim(coalesce(label || ': ', '') || coalesce(body, '')) as txt
    from {{ ref('int_openpublica_summary__bullet') }}
    where section = 'key_outcomes'
),

-- txt without the verb a motion asks for.
asked as (
    select
        b.*,
        regexp_replace(
            txt,
            '\m(motions?(?: [a-z]+){0,3} to )(approve|adopt|accept|authorize|confirm|grant|ratify|award|pass)\M',
            '\1act',
            'gi'
        ) as said
    from b
),

pos as (
    select
        b.*,
        txt ~* '\m(no (formal )?(vote|votes|action|decision)s? (was |were )?(taken|made|held)|no (formal )?(votes|action) (or decisions )?(were|was)|informational only|for information only)' as no_action,
        nullif(regexp_instr(said, '\m(approved|approves|approve|passed|passes|adopted|adopts|authorized|accepted|ratified|carried|granted|confirmed|awarded|reappointed|appointed)\M', 1, 1, 0, 'i'), 0) as p_approved,
        nullif(regexp_instr(said, '\m(denied|denies|rejected|failed|fails|defeated|voted down|vetoed)\M', 1, 1, 0, 'i'), 0) as p_failed,
        nullif(regexp_instr(said, '\m(postponed|continued|tabled|deferred|delayed)\M', 1, 1, 0, 'i'), 0) as p_postponed,
        nullif(regexp_instr(said, '\m(referred|transmitted|remanded|sent back)\M', 1, 1, 0, 'i'), 0) as p_referred
    from asked as b
),

parsed as (
    select
        p.*,
        case least(p_approved, p_failed, p_postponed, p_referred)
            when p_approved then 'approved'
            when p_failed then 'failed'
            when p_postponed then 'postponed'
            when p_referred then 'referred'
            else case when txt <> said then 'approved' end
        end as outcome,
        coalesce(
            regexp_match(txt, '\((\d{1,2})\s*[-–]\s*(\d{1,2})(?:\s*[-–]\s*\d{1,2})?\)'),
            regexp_match(txt, '\m(?:votes?|voted|vote of|passed|passes|approved|adopted|denied|failed|carried|unanimously)\s+(?:by\s+)?(?:a\s+)?(?:vote\s+of\s+)?(\d{1,2})\s*[-–]\s*(\d{1,2})\M', 'i'),
            regexp_match(txt, '\m(\d{1,2})\s*[-–]\s*(\d{1,2})\s+vote\M', 'i')
        ) as tally,
        (regexp_match(txt, '\m(\d{3,4}-\d{1,5}|\d{2}-\d{2,5})\M'))[1] as item_key
    from pos p
),

members as (
    select
        p.meeting_id,
        p.bullet_index,
        coalesce((
            select jsonb_agg(distinct trim(n))
            from regexp_matches(p.txt, '{{ list_re }}\s+(?:opposed|dissenting|dissented|voting no|voted no|voting nay)\M', 'g') as x
            cross join lateral regexp_split_to_table(x[1], '{{ split_re }}') as n
        ), '[]'::jsonb) as members_opposed,
        coalesce((
            select jsonb_agg(distinct trim(n))
            from regexp_matches(p.txt, '{{ list_re }}\s+(?:recused|abstained|abstaining|was recused|were recused)\M', 'g') as x
            cross join lateral regexp_split_to_table(x[1], '{{ split_re }}') as n
        ), '[]'::jsonb) as members_recused
    from parsed p
),

final as (
    select
        md5(p.meeting_id || ':' || p.bullet_index::text)                                        as openpublica_meeting_vote_id,
        p.meeting_id,
        p.bullet_index                                                                          as vote_index,
        coalesce(p.label, left(p.body, 160))                                                    as item_label,
        p.item_key,
        p.outcome,
        case when p.tally is not null and (p.tally[1]::int + p.tally[2]::int) between 2 and 25 then p.tally[1]::int end as yes_count,
        case when p.tally is not null and (p.tally[1]::int + p.tally[2]::int) between 2 and 25 then p.tally[2]::int end as no_count,
        p.txt ~* '\munanimous(ly)?\M'                                                           as is_unanimous,
        m.members_opposed,
        m.members_recused,
        p.txt                                                                                   as outcome_text
    from parsed p
    join members m using (meeting_id, bullet_index)
    where p.outcome is not null
      and not p.no_action
)

select
    f.openpublica_meeting_vote_id::text as openpublica_meeting_vote_id,
    f.meeting_id::text                  as meeting_id,
    f.vote_index::integer               as vote_index,
    f.item_label::text                  as item_label,
    f.item_key::text                    as item_key,
    f.outcome::text                     as outcome,
    f.yes_count::integer                as yes_count,
    f.no_count::integer                 as no_count,
    f.is_unanimous::boolean             as is_unanimous,
    f.members_opposed::jsonb            as members_opposed,
    f.members_recused::jsonb            as members_recused,
    f.outcome_text::text                as outcome_text
from final f
-- Only meetings in the served Open Publica mart (FK); the unit test feeds the bullets directly.
where f.meeting_id in (select meeting_id from {{ ref('meeting_openpublica') }})
