{# Is this URL or email domain a government's own: .gov, .mil or a state's .us name? (#5964) #}
{% macro is_government_domain(value) -%}
(substring(lower({{ value }}) from '^(?:https?://)?(?:[^/@]*@)?([^/:?#]+)') ~ '(\.gov|\.mil|\.[a-z]{2}\.us)$')
{%- endmacro %}

{# A URL as compared with another: no scheme, "www." or closing slash, lower case. (#5964) #}
{% macro bare_url(value) -%}
regexp_replace(lower({{ value }}), '^https?://(www\.)?|/+$', '', 'g')
{%- endmacro %}

{# Did the check end somewhere that isn't the site: a Google sign-in, or a "not found" page that answers 200? (#5964) #}
{% macro landed_nowhere(url) -%}
coalesce({{ url }}, '') ~* '(^https?://accounts\.google\.com/|/404\.html?([?]|$)|/site_not_found\.html)'
{%- endmacro %}

{# Is this address somebody else's page about the place: a directory, encyclopedia, league, job form, chamber of commerce
   or visitor site? None is the government's own website. validate_release.NOT_A_GOVERNMENT_SITE is the same list. (#5964) #}
{% macro is_not_a_government_site(url) -%}
substring(lower({{ url }}) from '^(?:https?://)?(?:www\.)?([^/:?#]+)') ~ '((^|\.)(akml\.org|hometownlocator\.com|city-data\.com|wikipedia\.org|okhistory\.org|hugook\.com|applitrack\.com)$|chamber\.(com|org|net)$|tourism|^(visit|discover(?!y)|explore(?!r)))'
{%- endmacro %}

{#
    One topic's open data table (#5964): the decisions a person has checked against the government's own record
    (seed decision_review), with place and body keys. An unchecked decision never gets here, and neither does one whose
    meeting we can't tie to exactly one government. Open Publica rows have no event_meeting_id, so they drop out too:
    that source names no license.
#}
{% macro local_action_index(decision_model, id_column, topic, columns) %}
select
    d.{{ id_column }}::text                 as {{ id_column }},
    p.jurisdiction_id::text                 as jurisdiction_id,
    b.governing_body_id::text               as governing_body_id,
    p.ocd_id::text                          as ocd_id,
    p.geoid::text                           as geoid,
    p.fips::text                            as fips,
    p.state_code::text                      as state_code,
    p.state::text                           as state,
    d.meeting_date::date                    as meeting_date,
    r.action_stage::text                    as action_stage,
    r.outcome::text                         as outcome,
    r.record_number::text                   as record_number,
    {%- for name, type in columns.items() %}
    r.{{ name }}::{{ type }}                as {{ name }},
    {%- endfor %}
    r.official_source_url::text             as official_source_url,
    r.source_type::text                     as source_type,
    r.verified_date::date                   as verified_date
from {{ ref(decision_model) }} as d
inner join {{ ref('decision_review') }} as r on r.decision_id = d.{{ id_column }} and r.topic = '{{ topic }}'
inner join {{ ref('event_meeting_jurisdiction') }} as mj on mj.event_meeting_id = d.event_meeting_id
inner join {{ ref('us_local_jurisdictions_portals') }} as p on p.jurisdiction_id = mj.jurisdiction_id
left join lateral (
    -- a meeting two bodies held together has no single body, so it gets none
    select min(g.governing_body_id) as governing_body_id
    from {{ ref('meeting_body') }} as mb
    inner join {{ ref('us_local_governing_bodies') }} as g
        on g.governing_body_id = mb.governing_body_id and g.jurisdiction_id = p.jurisdiction_id
    where mb.event_meeting_id = d.event_meeting_id
    having count(distinct g.governing_body_id) = 1
) as b on true
where d.meeting_date is not null
{% endmacro %}
