{#- Indexes use dbt's indexes config (named per build). A fixed-name "create index if not exists" post_hook is skipped on rebuild while the old table holds the name, and the index is lost with it (#2900). -#}
{{ config(
    materialized='table',
    indexes=[
        {'columns': ['place_kind', 'place_id']},
        {'columns': ['video_id']},
        {'columns': ['jurisdiction_id']},
    ],
) }}
/*
    Places we map, named in meetings of their own city or county (#2317).
    Grain: one row per (place_kind, place_id, video_id, passage_index).
    place_kind today: homeless_resource (shelters, food pantries, health centers, benefit offices).
    The method is the same for each mapped table; another kind is a new branch of `places`.

    Method: a gazetteer match of our own names. It is not open-ended entity recognition, and it
    uses no LLM: plain Postgres text matching, rebuilt on every dbt run.
      1. Passages come from int_homeless_transcript__passage: ~3-minute windows of meetings
         whose own words talk about homelessness or help for people without homes.
      2. A place counts only in a meeting of the same city (match_basis same_city) or the same
         county (same_county) as the place, through the video's jurisdiction.
      3. Its name must appear as a whole phrase, case-insensitive. The name must be at least 6
         characters long and distinctive: after removing generic words ("First Baptist Church",
         "Food Pantry", "Community Center"), at least 4 letters must be left, and they must
         not be the meeting's own jurisdiction name. The name must have two words or more, and
         a name that is a government's ("Marion County", "City of Atlanta", a state) is skipped:
         meetings name the government, not its office.
      4. A help word (homeless_help_regex) must be within about 250 characters of the name.
      5. Every row keeps a ts_headline excerpt with <mark>; a row without one is dropped
         (the match-evidence rule).
    name_shared is true when several places of that kind in the same jurisdiction share the
    name (for example two Salvation Army sites). The meeting may mean either, so each gets a row.

    Never linked: places whose location is withheld (domestic violence shelters). A quoted
    passage beside the place could reveal where it is.
*/

{%- set help_re = homeless_help_regex() %}
{%- set generic_re = "\\m(the|of|and|for|at|in|on|a|an|inc|llc|corp|co|food|foods|pantry|pantries|bank|banks|church|churches|chapel|community|center|centre|centers|ministries|ministry|mission|missions|shelter|shelters|services|service|house|home|homes|outreach|program|programs|kitchen|soup|st|saint|first|second|baptist|methodist|presbyterian|lutheran|catholic|episcopal|united|christian|fellowship|charities|charity|county|city|town|health|clinic|medical|family|families|resource|resources|assistance|office|wic|snap|location|site|main|street|avenue|road|north|south|east|west|new|life|hope|grace|faith|love)\\M" %}

with places as (
    select
        'homeless_resource'::text           as place_kind,
        resource_id                         as place_id,
        name                                as place_name,
        lower(name)                         as name_lc,
        -- The name's distinctive letters: generic words, spaces and punctuation removed.
        regexp_replace(regexp_replace(lower(name), '{{ generic_re }}', '', 'g'), '[^a-z]', '', 'g') as name_core,
        place_jurisdiction_id,
        county_jurisdiction_id
    from {{ ref('homeless_resource') }}
    where not location_withheld
      and length(name) >= 6
      and length(regexp_replace(regexp_replace(lower(name), '{{ generic_re }}', '', 'g'), '[^a-z]', '', 'g')) >= 4
      -- Two words or more: a one-word name ("Cameron", "Howard", "Accept") is a person, a park or a verb.
      and array_length(regexp_split_to_array(btrim(regexp_replace(lower(name), '^the\s+', '')), '\s+'), 1) >= 2
      -- A place listed under a government's name ("Marion County", "City of Atlanta", a state's
      -- name) is that government's office; meetings name the government, not the office.
      and lower(btrim(name)) !~ '^(city|county|town|village|state|parish|borough|township) of\M'
      and not (lower(btrim(name)) ~ '\m(county|parish|borough|city|township)$'
               and array_length(regexp_split_to_array(btrim(name), '\s+'), 1) <= 3)
      and lower(btrim(name)) not in (
          select lower(state_name) from (values {% for n in ['Alabama','Alaska','Arizona','Arkansas','California','Colorado','Connecticut','Delaware','Florida','Georgia','Hawaii','Idaho','Illinois','Indiana','Iowa','Kansas','Kentucky','Louisiana','Maine','Maryland','Massachusetts','Michigan','Minnesota','Mississippi','Missouri','Montana','Nebraska','Nevada','New Hampshire','New Jersey','New Mexico','New York','North Carolina','North Dakota','Ohio','Oklahoma','Oregon','Pennsylvania','Rhode Island','South Carolina','South Dakota','Tennessee','Texas','Utah','Vermont','Virginia','Washington','West Virginia','Wisconsin','Wyoming','District of Columbia'] %}('{{ n }}'){% if not loop.last %}, {% endif %}{% endfor %}) as s(state_name)
      )
),

place_jurisdiction as (
    select place_kind, place_id, place_name, name_lc, name_core, place_jurisdiction_id as jurisdiction_id, 'same_city'::text as match_basis
    from places where place_jurisdiction_id is not null
    union all
    select place_kind, place_id, place_name, name_lc, name_core, county_jurisdiction_id, 'same_county'
    from places where county_jurisdiction_id is not null
),

shared as (
    select place_kind, jurisdiction_id, name_lc, count(distinct place_id) > 1 as name_shared
    from place_jurisdiction
    group by 1, 2, 3
),

videos as (
    select
        video_id,
        nullif(trim(video_url), '')          as video_url,
        nullif(trim(title), '')              as meeting_title,
        case when event_date::date > current_date then null else event_date::date end as meeting_date,
        nullif(trim(jurisdiction_id), '')    as jurisdiction_id,
        nullif(trim(jurisdiction_name), '')  as jurisdiction_name,
        nullif(trim(state_code), '')         as state_code
    from {{ ref('event_youtube_with_jurisdiction') }}
    where video_id in (select video_id from {{ ref('int_homeless_transcript__passage') }})
      and nullif(trim(jurisdiction_id), '') is not null
),

passages as materialized (
    select
        p.video_id,
        p.passage_index,
        p.start_seconds,
        p.passage_text,
        lower(p.passage_text)               as text_lc,
        v.video_url,
        v.meeting_title,
        v.meeting_date,
        v.jurisdiction_id,
        v.jurisdiction_name,
        v.state_code
    from {{ ref('int_homeless_transcript__passage') }} as p
    inner join videos as v on v.video_id = p.video_id
),

-- Cheap substring test first, then the whole-phrase and nearby-help-word checks on the hits.
hits as (
    select
        pa.*,
        pj.place_kind,
        pj.place_id,
        pj.place_name,
        pj.match_basis,
        pj.name_lc,
        pj.name_core,
        strpos(pa.text_lc, pj.name_lc)      as pos
    from passages as pa
    inner join place_jurisdiction as pj on pj.jurisdiction_id = pa.jurisdiction_id
    where strpos(pa.text_lc, pj.name_lc) > 0
),

matched as (
    select h.*
    from hits as h
    where h.text_lc ~ ('\y' || regexp_replace(h.name_lc, '([.^$*+?()\[\]{}|\\-])', '\\\1', 'g') || '\y')
      and substr(h.text_lc, greatest(h.pos - 250, 1), length(h.name_lc) + 500) ~* '{{ help_re }}'
      -- A place named after the government itself ("Hennepin County" WIC office, "City of
      -- Sioux Falls") would match every meeting there: its distinctive letters can't be the
      -- jurisdiction's own name.
      and strpos(regexp_replace(lower(coalesce(h.jurisdiction_name, '')), '[^a-z]', '', 'g'), h.name_core) = 0
),

-- One row per place, meeting and passage: same_city wins over same_county.
picked as (
    select distinct on (place_kind, place_id, video_id, passage_index) *
    from matched
    order by place_kind, place_id, video_id, passage_index, (match_basis = 'same_city') desc
),

with_evidence as (
    select
        pk.*,
        ts_headline(
            'english',
            pk.passage_text,
            phraseto_tsquery('english', pk.place_name),
            'StartSel=<mark>, StopSel=</mark>, MaxFragments=1, MaxWords=45, MinWords=15'
        ) as excerpt_html
    from picked as pk
)

select
    md5(e.place_kind || '|' || e.place_id || '|' || e.video_id || '|' || e.passage_index)::text as place_meeting_mention_id,
    e.place_kind::text                                         as place_kind,
    e.place_id::text                                           as place_id,
    e.place_name::text                                         as place_name,
    e.video_id::text                                           as video_id,
    e.passage_index::int                                       as passage_index,
    e.start_seconds::numeric                                   as start_seconds,
    case
        when e.video_url is not null and e.start_seconds is not null
            then e.video_url || case when e.video_url like '%?%' then '&' else '?' end || 't=' || floor(e.start_seconds)::int
        else e.video_url
    end::text                                                  as video_url,
    e.meeting_title::text                                      as meeting_title,
    e.meeting_date::date                                       as meeting_date,
    e.jurisdiction_id::text                                    as jurisdiction_id,
    e.jurisdiction_name::text                                  as jurisdiction_name,
    e.state_code::text                                         as state_code,
    {{ state_code_to_name('e.state_code') }}::text             as state,
    e.match_basis::text                                        as match_basis,
    coalesce(s.name_shared, false)::boolean                    as name_shared,
    e.excerpt_html::text                                       as excerpt_html
from with_evidence as e
left join shared as s
    on s.place_kind = e.place_kind and s.jurisdiction_id = e.jurisdiction_id and s.name_lc = e.name_lc
where e.excerpt_html like '%<mark>%'
