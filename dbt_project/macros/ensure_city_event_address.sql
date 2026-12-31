{# The street address a CivicPlus calendar entry prints (#5780). scrapers.venues.civicplus_calendar adds the same column; the
   table is bronze_city_event (#4397). ALTER takes a lock, so it runs only when the table is there without the column. #}
{% macro ensure_city_event_address() -%}
do $$
begin
    if to_regclass('bronze.bronze_city_event') is not null and not exists (
        select 1 from information_schema.columns
        where table_schema = 'bronze' and table_name = 'bronze_city_event' and column_name = 'address_text'
    ) then
        alter table bronze.bronze_city_event add column address_text text;
    end if;
end $$
{%- endmacro %}
