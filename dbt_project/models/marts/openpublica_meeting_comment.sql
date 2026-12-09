/*
    public-ready: gold.openpublica_meeting_comment — who spoke, on what, and which side, from Open Publica's
    "Public Comments & Testimony" (#2772).

    GRAIN: one row per public-comment bullet that names a speaker or a topic. Bullets saying nobody spoke, and
           catch-all bullets ("Other comments"), have no row.
    PK   : openpublica_meeting_comment_id (md5 of meeting_id and comment_index)
    FK   : meeting_id -> meeting_openpublica; openpublica_meeting_vote_id -> openpublica_meeting_vote

    Speaker (AGENTS.md privacy): the label reads "Name (Role or Organization)"; with no usable label, the bullet may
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

{%- set official_re = "council|mayor|commissioner|alder|supervisor|trustee|selectm|clerk|(city|town|county|village) (manager|administrator|attorney|engineer|planner|staff)|city staff|staff member|superintendent|police chief|fire chief|state (representative|senator)|board member|school board" -%}
{%- set name4_re = "[A-Z][a-zA-Z''.-]+(?: [A-Z]\\.)?(?: [A-Z][a-zA-Z''.-]+){1,3}" -%}
{%- set verb_re = "of|from|said|says|spoke|speaks|expressed|urged|asked|requested|addressed|questioned|supported|opposed|thanked|criticized|raised|stated|noted|voiced|called|argued|described|shared|commented|presented|provided|praised|objected|complained|discussed|encouraged|invited|announced|reported|highlighted|recommended|testified|cited|emphasized|offered" -%}
{%- set stop_re = "during|the|a|an|several|multiple|many|some|two|three|four|five|one|residents?|neighbors?|speakers?|members?|public|appellant|applicant|environmental|staff|council|mayor|commissioner|commissioners|councilmember|councilmembers|board|city|town|county|a resident|other|another|both|all" -%}
{%- set topic_re = "ordinance|resolution|plan|budget|fees?|project|road|street|program|services?|update|report|comments?|hearing|zoning|tax|park|cuts?|policy|center|district|transit|housing|item|agenda|calendar|appointments?|rezoning|development|proposal|amendment" -%}

with

b as (
    select meeting_id, bullet_index, label, body
    from {{ ref('int_openpublica_summary__bullet') }}
    where section = 'public_comment'
),

kept as (
    select *
    from b
    where not coalesce(label ~* '^(other|additional|general|miscellaneous|remaining|several|multiple|various)\M', false)
      and not coalesce(body ~* '^(no|none)\M.{0,40}\m(public|speakers?|comments?|one)\M', false)
),

speaker as (
    select
        k.*,
        trim(regexp_replace(coalesce(k.label, ''), '\s*\(.*$', ''))                       as label_name,
        nullif(trim(substring(coalesce(k.label, '') from '\((.*)\)\s*$')), '')           as label_role,
        -- No usable label: the bullet may open with the speaker ("Toby Seavey of ...", "Ana Tapia (resident) ...").
        substring(coalesce(k.body, '') from '^({{ name4_re }})(?=\s*\(|,|\s+(?:{{ verb_re }})\M)') as body_name,
        nullif(trim(substring(coalesce(k.body, '') from '^{{ name4_re }}\s*\(([^)]*)\)')), '')     as body_role
    from kept k
),

picked as (
    select
        s.*,
        s.label_name ~ '^[A-Z][a-zA-Z''.-]+( [A-Z]\.?)?( [A-Z][a-zA-Z''.-]+){1,2}$'
            and s.label_name !~* '\m({{ topic_re }})\M'                                   as label_is_person,
        s.body_name is not null
            and s.body_name !~* '^({{ stop_re }})\M'
            and s.body_name !~* '\m({{ topic_re }})\M'                                    as body_is_person
    from speaker s
),

chosen as (
    select
        p.*,
        case when p.label_is_person then p.label_name when p.body_is_person then p.body_name end as name_part,
        case when p.label_is_person or not p.body_is_person then p.label_role else p.body_role end as role_raw,
        p.label_is_person or p.body_is_person                                                     as is_person
    from picked p
),

classified as (
    select
        s.*,
        case when s.role_raw ~* '^public (comment|hearing|testimony)' then null else s.role_raw end as speaker_role,
        coalesce(s.role_raw ~* '({{ official_re }})', false)                                      as is_official,
        coalesce(s.body, '')                                                                       as txt
    from chosen s
),

sided as (
    select
        c.*,
        c.txt ~* '\m(oppos(e|ed|es|ing|ition)|against|urged (the )?(denial|rejection)|urged (the )?(council|board|commission) to (reject|deny|vote no|vote against)|requested (an? )?(indefinite )?(postponement|delay|denial)|asked (the )?(council|board|commission) to (deny|reject|delay|postpone|vote no)|objected|objects? to|do(es)? not support|did not support)\M' as hit_against,
        c.txt ~* '\m(support(s|ed|ing)?|in favou?r|urged (approval|adoption|passage|support)|urged (the )?(council|board|commission) to (approve|adopt|pass|support|fund)|endorsed?|backed)\M'
            and c.txt !~* '\m(do(es)? not|did not|n''t) support' as hit_for,
        c.txt ~* '\m(concerns?|concerned|worr(y|ies|ied)|questions?|questioned|cautioned)\M'          as hit_concern,
        (regexp_match(c.txt, '\m(\d{3,4}-\d{1,5}|\d{2}-\d{2,5})\M'))[1]                             as item_key
    from classified c
),

final as (
    select
        md5(s.meeting_id || ':' || s.bullet_index::text) as openpublica_meeting_comment_id,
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
