{#-
    How the place of a private home is said (#5560, #5636). Each name is written to stand after "in": "a home in …".

        in the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave (ZIP 35401)      its block has 10 or more homes
        in northeast Springfield near Main St and I-20 (ZIP 35404)                            any other home: part of its town, and up to two main roads
        in Census tract 125.02                                                                we hold no street or town names for the tract

    int_census__home_area puts the first two together. web_app/src/utils/hiddenAddress.ts recognizes all three: change both together.
-#}
{% macro home_area_name(tract_geoid) -%}
'Census tract ' || ltrim(substr({{ tract_geoid }}, 6, 4), '0')
    || case when substr({{ tract_geoid }}, 10, 2) <> '00' then '.' || substr({{ tract_geoid }}, 10, 2) else '' end
{%- endmacro %}


{#- " (ZIP 35401)", or nothing when the area has no one ZIP Code. -#}
{% macro home_area_zip(zcta) -%}
coalesce(' (ZIP ' || {{ zcta }} || ')', '')
{%- endmacro %}


{#- "A", "A and B", "A, B, C and D" from an array of names. -#}
{% macro names_in_words(names) -%}
case when cardinality({{ names }}) < 2 then ({{ names }})[1]
     else array_to_string(({{ names }})[1:cardinality({{ names }}) - 1], ', ') || ' and ' || ({{ names }})[cardinality({{ names }})] end
{%- endmacro %}


{#- A street's name without its compass word, so the "McFarland Blvd" and "McFarland Blvd E" parts of one road are one street. A name
    that is only a letter and a type ("E St", "Avenue S") keeps it. A numbered highway is its number: "Hwy 69 S" is "State Rte 69". -#}
{% macro street_base_name(name) -%}
coalesce('route ' || substring({{ name }} from '^(?:(?:State|US|Old|N|S|E|W) )*(?:Hwy|Rte|Highway|Route) (\d+)\M'),
regexp_replace(regexp_replace({{ name }}, '(?<=\S \S+) (N|S|E|W|NE|NW|SE|SW)$', ''), '^(N|S|E|W|NE|NW|SE|SW) (?=\S+ \S)', ''))
{%- endmacro %}


{#- What a street with these spellings is called (an aggregate): its one name, the longest spelling of a numbered highway, else the
    name without its compass word. -#}
{% macro street_shown_name(name, base_name, length) -%}
case when count(distinct {{ name }}) = 1 then min({{ name }})
     when {{ base_name }} like 'route %' then (array_agg({{ name }} order by {{ length }} desc, {{ name }}))[1]
     else {{ base_name }} end
{%- endmacro %}
