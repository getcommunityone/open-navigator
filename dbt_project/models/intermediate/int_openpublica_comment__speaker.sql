/*
    #2785: who spoke in each Open Publica "Public Comments & Testimony" bullet, as written (full name). PRIVATE:
    read by gold.openpublica_meeting_comment (which shows private people only as "First L.") and by the bronze name
    map bronze.bronze_openpublica_comment_speaker. Never published to public.

    GRAIN: one row per kept public-comment bullet (nobody-spoke and catch-all bullets dropped).

    Speaker: the label reads "Name (Role or Organization)"; with no usable label, the bullet may open with the name
    ("Toby Seavey of ...", "Ana Tapia (resident) expressed ..."). A label naming a topic has no speaker. When the role
    names a public office or government staff, is_official is true. "(Public Comment on ...)" is not a role.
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
)

select
    md5(c.meeting_id || ':' || c.bullet_index::text)::text            as openpublica_meeting_comment_id,
    c.meeting_id::text                                                as meeting_id,
    c.bullet_index::integer                                           as comment_index,
    (case when c.is_person then c.name_part end)::text                as speaker_name,
    c.speaker_role::text                                              as speaker_role,
    c.is_official::boolean                                            as is_official,
    coalesce(c.is_person, false)::boolean                             as is_person,
    c.txt::text                                                       as comment_text
from classified c
