{# Is this URL or email domain a government's own: .gov, .mil or a state's .us name? (#5964) #}
{% macro is_government_domain(value) -%}
(substring(lower({{ value }}) from '^(?:https?://)?(?:[^/@]*@)?([^/:?#]+)') ~ '(\.gov|\.mil|\.[a-z]{2}\.us)$')
{%- endmacro %}

{# A URL as compared with another: no scheme, "www." or closing slash, lower case. (#5964) #}
{% macro bare_url(value) -%}
regexp_replace(lower({{ value }}), '^https?://(www\.)?|/+$', '', 'g')
{%- endmacro %}

{# Did the check end somewhere that isn't a site of its own: a Google sign-in or search page, Facebook, a parked address, a
   vendor's front page, or a "not found" page that answers 200? (#5964) #}
{% macro landed_nowhere(url) -%}
coalesce({{ url }}, '') ~* '(^https?://accounts\.google\.com/|^https?://(www\.)?(google|facebook|bitly|proudcity)\.com(/|$)|^https?://ww[0-9]+\.|/404\.html?([?]|$)|/site_not_found\.html|/cgi-sys/(suspendedpage|defaultwebpage)\.cgi)'
{%- endmacro %}

{# Is this address somebody else's page about the place: a directory, encyclopedia, league, job form, chamber of commerce
   or visitor site? None is the government's own website. validate_release.NOT_A_GOVERNMENT_SITE is the same list. (#5964) #}
{% macro is_not_a_government_site(url) -%}
substring(lower({{ url }}) from '^(?:https?://)?(?:www\.)?([^/:?#]+)') ~ '((^|\.)(akml\.org|hometownlocator\.com|city-data\.com|wikipedia\.org|okhistory\.org|hugook\.com|applitrack\.com|dalehollowlake\.org|lawrencecc\.org|bestplaces\.net|skyways\.org|westportindianabusinesses\.org)$|chamber\.(com|org|net)$|(chapel|poa|hoa)\.(com|org|net)$|tourism|merchants|genweb|^(visit|discover(?!y)|explore(?!r)))'
{%- endmacro %}

{# Is this a page of one office (police, sheriff, clerk, fire, a water authority, a surveyor), a payment page or an
   email address, rather than the government's main site? "Police jury" is Louisiana's name for a parish council.
   validate_release.ONE_OFFICE_SITE is the same pattern. (#5964) #}
{% macro is_one_office_site(url) -%}
{{ bare_url(url) }} ~ '(?:@|^[^/]*(?:police(?!jury)|sheriff|clerk|authority|ncourt|paythatticket|boropres|recycling|gearup)|^rpc\.|^[^/]*(?:pd|coso|fire|911)(?:[a-z]{2})?\.(?:gov|org|com|net|us)(?:/|$)|/.*(?:surveyor|sheriff|police-dep|onlinepayment))'
{%- endmacro %}

{# Does the address belong to the town or township around this village or city? Both can have the same name. "town of" says
   so only where a town is never a city, village or borough; elsewhere it is often the place itself.
   (#5964) #}
{% macro is_surrounding_town_site(url, type, name, state_code) -%}
({{ type }} = 'city' and {{ name }} !~* 'township' and (
    {{ bare_url(url) }} ~ '^[^/]*(?:township|twp)'
    or ({{ state_code }} in ('CT', 'NY', 'VT', 'WI') and {{ bare_url(url) }} ~ '^(?:townof|town\.)')
))
{%- endmacro %}

{# Two cities or towns of one state claim one address: is it the first one's? me and other are aliases of the same columns
   (squashed_name, jurisdiction_type, state_code, is_separate). In order: a town the Census counts as merged with its city
   has no site of its own; then the address holds one full name and not the other; then, for one name, the word for its
   kind of government. "Town of" is a county subdivision only in New England, New York and Wisconsin. (#5964) #}
{% macro has_the_better_claim(address, me, other) -%}
{%- set host = "regexp_replace(split_part(" ~ address ~ ", '/', 1), '[^a-z]', '', 'g')" -%}
{%- set subdivision = "(" ~ host ~ " ~ '(twp|township)' or (" ~ host ~ " ~ 'townof' and " ~ me ~ ".state_code in ('CT', 'MA', 'ME', 'NH', 'NY', 'RI', 'VT', 'WI')))" -%}
case
    when {{ me }}.is_separate <> {{ other }}.is_separate then {{ me }}.is_separate
    when {{ me }}.squashed_name <> {{ other }}.squashed_name then
        strpos({{ host }}, {{ me }}.squashed_name) > 0
        and (strpos({{ host }}, {{ other }}.squashed_name) = 0 or strpos({{ me }}.squashed_name, {{ other }}.squashed_name) > 0)
    when {{ me }}.jurisdiction_type = {{ other }}.jurisdiction_type then false
    when {{ me }}.jurisdiction_type = 'town' then {{ subdivision }}
    else {{ host }} ~ '(cityof|villageof|boroughof|townof)' and not {{ subdivision }}
end
{%- endmacro %}

{# Does the host hold a word of the place's name, or the whole name when it is short? Not the path: a directory has a page
   named after every place. (#5964) #}
{% macro holds_place_name(url, name) -%}
exists (
    select 1
    from regexp_split_to_table(lower(replace({{ name }}, '''', '')), '[^a-z]+') as word
    where (length(word) > 3 or word = regexp_replace(lower({{ name }}), '[^a-z]', '', 'g'))
      and word not in ('city', 'town', 'township', 'village', 'county', 'borough', 'charter', 'parish', 'district',
                       'school', 'municipality', 'consolidated', 'government', 'metropolitan', 'plantation')
      and strpos(regexp_replace(split_part({{ bare_url(url) }}, '/', 1), '[^a-z]', '', 'g'), word) > 0
)
{%- endmacro %}

{# Is this the name of a public body? It has to hold a word for one (board, council, commission), and must not be a
   meeting ("Work Session"), a staff office ("City Clerk"), or a test or retired entry ("DO NOT USE"). Vendor calendars
   hold all of these. validate_release.BODY_WORD and NOT_A_BODY are the same patterns, with \b for \y. (#5964) #}
{% macro is_public_body_name(name) -%}
({{ name }} ~* '\y(?:boards?|selectboards?|councils?|commissions?|commissioners?|committees?|subcommittees?|authority|task ?force|assembly|aldermen|trustees|supervisors|selectmen|canvassers|legislature|legislators|court|panel|caucus|corporation|agency|(?:work|working|advisory) ?(?:group|body)|workgroup|district|organization)\y'
 and {{ name }} !~* '(?:municipal court|do not use|don.?t use|\yold$|\ycancell?ed$|\yonly$|^test\y|\ytraining$|testing &|none selected|\ycommittee \d+$|- \d+$|^boards or|\yday$|\y20\d\d\y|\ysessions?\y|\yworkshops?\y|\yhearings\y|\yretreat\y|\ygathering\y|\yconsultation\y|public comment|\yspecial (?:called )?meeting|\y(?:emergency|informal|organizational) meeting|\yhoa\y|^term end|\y(?:office|dept|department|division|director|manager|staff|clerk|team|sag)$|^(?!.*(?:board|commission|committee|council)$)(?:(?:office|clerk|department|division) |.*/)|^(?:council )?chief of staff|^clerk (?:of|to) |freeholders|commissioners zoning$|\ycsc$|^(.+) \1$)')
{%- endmacro %}

{# Is this an inner page, not a home page? Somebody else's page about a place, or one office's page, has a path. A school
   district's site often has one too, so only paths that name another owner count there.
   validate_release.INNER_PAGE and SCHOOL_INNER_PAGE are the same patterns. (#5964) #}
{% macro is_inner_page(url, type) -%}
(case when {{ type }} = 'school_district' then {{ bare_url(url) }} ~ '/(?:page|districts|municipal-services)/'
      else {{ bare_url(url) }} ~ '/(?!(?:main|home|wp|index[^/]*|default[^/]*)$)' end)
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
