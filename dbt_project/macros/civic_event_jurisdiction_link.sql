{#-
    When civic_event's own jurisdiction_id may link a meeting to a government (#5470). One place, so
    event_meeting_jurisdiction and its singular test can't drift apart.

    civic_event_government_agrees: the government's state, name and kind match the meeting's own.
    civic_event_body_conflicts: the body that met belongs to another government, so the meeting stays unlinked:
      - a school board or school committee under a government that isn't a school district;
      - a county body (county commission, county board) under a government that isn't a county;
      - a city or town council that names another city in the state and not this one.
-#}

{% macro civic_event_government_agrees(meeting, government) -%}
(
        {{ government }}.state_code = {{ meeting }}.state_code
    and lower(btrim({{ meeting }}.jurisdiction_name))
        in (lower({{ government }}.name), lower({{ government }}.name) || ' ' || {{ government }}.jurisdiction_type)
    and case {{ meeting }}.jurisdiction_type
            when 'municipality' then {{ government }}.jurisdiction_type in ('city', 'town')
            when 'city' then {{ government }}.jurisdiction_type in ('city', 'town')
            when 'township' then {{ government }}.jurisdiction_type = 'town'
            else {{ government }}.jurisdiction_type = {{ meeting }}.jurisdiction_type
        end
)
{%- endmacro %}

{% macro civic_event_body_conflicts(meeting, government) -%}
(
       ({{ government }}.jurisdiction_type <> 'school_district'
        and coalesce({{ meeting }}.body_name, '') ~* 'board of education|school (board|committee)')
    or ({{ government }}.jurisdiction_type not in ('county', 'school_district')
        and coalesce({{ meeting }}.body_name, '') ~* '\mcounty (commission|board|council)')
    or (
            coalesce({{ meeting }}.body_name, '') !~* ('\m' || {{ regex_escape(government ~ '.name') }} || '\M')
        and exists (
            select 1
            from {{ ref('jurisdictions') }} as other_government
            where other_government.state_code = {{ government }}.state_code
              and other_government.jurisdiction_type in ('city', 'town')
              and other_government.name <> {{ government }}.name
              and {{ meeting }}.body_name
                  ~* ('\m' || {{ regex_escape('other_government.name') }} || ' (city|town) council\M')
        )
    )
)
{%- endmacro %}
