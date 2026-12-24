{% macro loc_name_letters(col) -%}
{#- A place name as plain letters, with "Saint" written "st", to compare our name with a Library of Congress one (#4839). -#}
regexp_replace(regexp_replace(lower({{ col }}), '\msaint(e?)\M', 'st\1', 'g'), '[^a-z]', '', 'g')
{%- endmacro %}
