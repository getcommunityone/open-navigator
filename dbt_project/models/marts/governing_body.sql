{{ config(
    materialized='table',
    on_schema_change='fail',
    contract={'enforced': true},
    tags=['marts', 'bodies', 'api'],
    indexes=[
      {'columns': ['governing_body_id'], 'unique': True},
      {'columns': ['jurisdiction_id'], 'type': 'btree'}
    ]
) }}

/*
    governing_body (#1442): the bodies that govern a place, one row per jurisdiction x body.

    From meetings (int_meeting_body__matched: YouTube titles and the AI body name, Legistar/Granicus body fields,
    scraped agenda/minutes body names) and from rosters (int_body_member__candidate, #1443: officials data,
    Legistar office records, OpenStates chambers), so a place with a mayor or council members has a governing body
    even before we hold any of its meetings.

    Every government (county, city, town, school district) has one primary body (#2536), even when we hold no meeting
    or roster for it: is_primary is true for exactly one row, and `sources` is empty when nothing but the law tells us
    the body exists. A Census community with no government of its own gets none (governing_jurisdiction_id says who does).
    body_name, first that has one (name_source):
      observed  the multi-word name most meetings use for the body (ties: the longer name);
      source    a named source: CivicPatch (int_governing_body__source_name), Legistar rosters, OpenStates chambers;
      default   the usual name for its state and type (seed governing_body_default_names). Never show it as observed.
    A school board's name is never 'observed': the title rules turn every spelling into "Board of Education".
    meeting_count: distinct meeting dates on file (re-uploads and the same meeting from two sources count once);
    undated meetings count once each.
    is_primary: the place's own legislative body (city council / county commission / a school district's board).
    body_group / body_subtype (#3092): the owner's kinds of local body. The seed body_type_group maps every body_type to a
    group and a default subtype; name rules then recognise a town meeting or representative town meeting (any type but a
    state chamber), a board of selectmen, aldermen or county commissioners/supervisors (governing), special districts by
    what they run (water and sewer, fire, transit, parks, industrial development) among boards and authorities, and
    advisory committees, boards and commissions. A body_type missing from the seed is body_group 'unknown'.
    Design: web_docs/docs/development/governing-bodies.md
*/

with meeting as (
    select * from {{ ref('int_meeting_body__matched') }}
),

jur as (
    select jurisdiction_id, name, jurisdiction_type, state_code, state_name,
           case when jurisdiction_type = 'city' then
               case lsad when '25' then 'city' when '43' then 'town' when '47' then 'village' when '21' then 'borough' end
           end as government_form,
           -- the body a government must have: its main body, or the school board of a real district (F = not a district)
           case when jurisdiction_type in ('county', 'city', 'town') and is_government then 'governing_body'
                when jurisdiction_type = 'school_district' and funcstat is distinct from 'F' then 'school_board'
           end as required_body_key
    from {{ ref('jurisdictions') }}
),

meeting_body_stats as (
    select
        m.jurisdiction_id,
        m.body_key,
        count(distinct coalesce(m.meeting_date::text, m.source || ':' || m.source_key)) as meeting_count,
        min(m.meeting_date)                                                   as first_meeting_date,
        max(m.meeting_date)                                                   as last_meeting_date,
        string_agg(distinct m.source, ',' order by m.source)                  as sources
    from meeting as m
    group by m.jurisdiction_id, m.body_key
),

name_vote as (
    select distinct on (m.jurisdiction_id, m.body_key)
        m.jurisdiction_id,
        m.body_key,
        m.body_name
    from meeting as m
    where m.body_name is not null
      and m.body_key <> 'school_board'
    group by m.jurisdiction_id, m.body_key, m.body_name
    -- A multi-word name ("City Council") beats a bare one ("Council") some sources use.
    order by m.jurisdiction_id, m.body_key, (position(' ' in m.body_name) > 0) desc, count(*) desc,
             length(m.body_name) desc, m.body_name
),

type_vote as (
    select distinct on (m.jurisdiction_id, m.body_key)
        m.jurisdiction_id,
        m.body_key,
        m.body_type
    from meeting as m
    group by m.jurisdiction_id, m.body_key, m.body_type
    order by m.jurisdiction_id, m.body_key, count(*) desc, m.body_type
),

-- Bodies known from a roster (officials data, Legistar office records, OpenStates chambers; #1443), meetings or not.
roster_body as (
    select
        c.jurisdiction_id,
        c.body_key,
        max(c.body_name) filter (where c.body_key <> 'school_board') as body_name,
        max(c.body_type) as body_type,
        string_agg(distinct case when c.source in ('officials', 'council_roster') then 'roster' else c.source end, ','
                   order by case when c.source in ('officials', 'council_roster') then 'roster' else c.source end) as sources
    from {{ ref('int_body_member__candidate') }} as c
    join jur as j on j.jurisdiction_id = c.jurisdiction_id
    group by c.jurisdiction_id, c.body_key
),

body as (
    select jurisdiction_id, body_key from meeting_body_stats
    union
    select jurisdiction_id, body_key from roster_body
    union
    select jurisdiction_id, required_body_key from jur where required_body_key is not null
),

source_name as (
    select * from {{ ref('int_governing_body__source_name') }}
),

-- The usual name by state, type and form: the state's own row beats the US row, a row for the form beats one without.
default_name as (
    select distinct on (b.jurisdiction_id, b.body_key)
        b.jurisdiction_id,
        b.body_key,
        d.body_name
    from body as b
    join jur as j on j.jurisdiction_id = b.jurisdiction_id
    join {{ ref('governing_body_default_names') }} as d
        on d.jurisdiction_type = case when b.body_key = 'school_board' then 'school_district' else j.jurisdiction_type end
       and d.state_code in (j.state_code, 'US')
       and (d.government_form is null or d.government_form = j.government_form)
    where b.body_key in ('governing_body', 'school_board')
    order by b.jurisdiction_id, b.body_key, (d.state_code = 'US'), (d.government_form is null)
),

typed as (
select
    md5(b.jurisdiction_id || '|' || b.body_key)::text                       as governing_body_id,
    b.jurisdiction_id::text                                                  as jurisdiction_id,
    j.state_code::text                                                       as state_code,
    j.state_name::text                                                       as state,
    b.body_key::text                                                         as body_key,
    coalesce(
        nv.body_name,
        sn.body_name,
        r.body_name,
        dn.body_name,
        initcap(replace(b.body_key, '_', ' '))
    )::text                                                                  as body_name,
    (case
        when nv.body_name is not null then 'observed'
        when coalesce(sn.body_name, r.body_name) is not null then 'source'
        else 'default'
    end)::text                                                               as name_source,
    coalesce(
        tv.body_type,
        r.body_type,
        case
            when b.body_key = 'school_board' then 'school_board'
            when j.jurisdiction_type = 'county' then 'county_commission'
            else 'council'
        end
    )::text                                                                  as body_type,
    (b.body_key in ('governing_body', 'legislature_upper', 'legislature_lower')
        or (b.body_key = 'school_board' and j.jurisdiction_type = 'school_district'))::boolean as is_primary,
    coalesce(s.meeting_count, 0)::integer                                    as meeting_count,
    s.first_meeting_date::date                                               as first_meeting_date,
    s.last_meeting_date::date                                                as last_meeting_date,
    concat_ws(',', s.sources, r.sources, sn.source)::text                               as sources
from body as b
join jur as j on j.jurisdiction_id = b.jurisdiction_id
left join meeting_body_stats as s on s.jurisdiction_id = b.jurisdiction_id and s.body_key = b.body_key
left join name_vote as nv on nv.jurisdiction_id = b.jurisdiction_id and nv.body_key = b.body_key
left join type_vote as tv on tv.jurisdiction_id = b.jurisdiction_id and tv.body_key = b.body_key
left join roster_body as r on r.jurisdiction_id = b.jurisdiction_id and r.body_key = b.body_key
left join source_name as sn on sn.jurisdiction_id = b.jurisdiction_id and sn.body_key = b.body_key
left join default_name as dn on dn.jurisdiction_id = b.jurisdiction_id and dn.body_key = b.body_key
),

-- #3092: the owner's kinds of local body. First match wins; the seed gives the default for the body_type.
classified as (
    select
        t.*,
        case
            when t.body_type not in ('legislature_chamber', 'committee')
                 and t.body_name ~* '\mrepresentative town meeting\M'
                 and t.body_name !~* '\m(committee|association|study)\M'
                then 'representative_town_meeting'
            when t.body_type not in ('legislature_chamber', 'committee') and t.body_name ~* '\mtown meeting\M'
                 and t.body_name !~* '\m(committee|association|study)\M'
                then 'town_meeting'
            when t.body_type in ('board', 'commission', 'committee')
                 and t.body_name ~* '\m(select ?(men|women|man|woman|board|persons?)|selectboard|alderm[ae]n|alderpersons?)\M'
                then 'select_board'
            when t.body_type in ('board', 'commission')
                 and t.body_name ~* '\m(board of (county )?(commissioners|supervisors)|county (board|commission)( of)? (commissioners|supervisors)|county commissioners|fiscal court|commissioners court|quorum court|police jury)\M'
                then 'county_commission'
            when t.body_type in ('committee', 'board', 'commission') and t.body_name ~* '\m(advisory|task force)\M'
                then 'advisory'
            when t.body_type in ('board', 'authority')
                 and t.body_name ~* '\m(water|sewer|wastewater|sanitation|sanitary|utilit(y|ies)|stormwater)\M'
                then 'water_sewer'
            when t.body_type in ('board', 'authority') and t.body_name ~* '\m(fire|fire protection|emergency services)\M'
                then 'fire'
            when t.body_type in ('board', 'authority') and t.body_name ~* '\m(transit|transportation authority|airport|port authority)\M'
                then 'transit'
            when t.body_type in ('board', 'authority') and t.body_name ~* '\mparks? (and recreation )?district\M'
                then 'parks'
            when t.body_type in ('board', 'authority', 'commission')
                 and t.body_name ~* '\m(industrial development|economic development (authority|corporation))\M'
                then 'industrial_development'
            when t.body_type = 'committee' and t.body_name ~* '\mcommittee of the whole\M' then 'committee_of_the_whole'
            when t.body_type in ('board', 'commission')
                 and t.body_name ~* '\m(ethics|civil service|police (review|oversight|commission)|civilian review|conservation|library|trustees of the library)\M'
                then 'oversight'
        end as name_subtype,
        g.body_group as seed_group,
        g.body_subtype as seed_subtype
    from typed as t
    left join {{ ref('body_type_group') }} as g on g.body_type = t.body_type
)

select
    governing_body_id,
    jurisdiction_id,
    state_code,
    state,
    body_key,
    body_name,
    body_type,
    (case
        when name_subtype in ('representative_town_meeting', 'town_meeting', 'select_board', 'county_commission') then 'governing'
        when name_subtype in ('water_sewer', 'fire', 'transit', 'parks', 'industrial_development') then 'special_district'
        when name_subtype = 'advisory' and body_type = 'committee' then 'committee'
        when name_subtype in ('advisory', 'oversight') then 'board_commission'
        else coalesce(seed_group, 'unknown')
    end)::text                                                               as body_group,
    coalesce(name_subtype, seed_subtype)::text                               as body_subtype,
    is_primary,
    meeting_count,
    first_meeting_date,
    last_meeting_date,
    sources,
    name_source
from classified
