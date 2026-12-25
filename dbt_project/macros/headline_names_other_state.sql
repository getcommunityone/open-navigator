{#
    True when a headline names a US state other than the outlet's own (#5243): a Florida crime story carried by an Atlanta
    news site is not Atlanta news. Case-sensitive whole words. The home state's name is taken out first, so a West Virginia
    headline never matches "Virginia". Not a match: "Washington" on its own (the capital, and many people and streets), and
    a state name that begins a street, park, school, county or neighbourhood name ("Virginia-Highland", "Florida Avenue").
#}
{% macro headline_names_other_state(title, home_state_code) -%}
exists (
    select 1
    from {{ ref('jurisdictions') }} as other_state
    join {{ ref('jurisdictions') }} as home_state
        on home_state.jurisdiction_type = 'state' and home_state.state_code = {{ home_state_code }}
    where other_state.jurisdiction_type = 'state'
      and other_state.state_code <> {{ home_state_code }}
      and replace(coalesce({{ title }}, ''), home_state.state_name, '') ~ (
          '\m' || case other_state.state_name when 'Washington' then 'Washington [Ss]tate' else other_state.state_name end
          || '\M(?!(\s|-)+(Street|St|Avenue|Ave|Road|Rd|Drive|Dr|Boulevard|Blvd|Highway|Hwy|Lane|Way|Place|Square|Park|'
          || 'Highlands?|Heights|County|City|Township|High|Middle|Elementary|School|University|Times|Tech)\M)'
      )
)
{%- endmacro %}
