{% macro grant_public_reader_relation(name) %}
{#-
    Grant public_reader SELECT on one serving relation (#3588).

    Migration 119 revoked the blanket default privilege from migration 112, so a
    table the API creates in public is not readable. This grants only the
    relation publish_public_serving just built. No-op when the role does not
    exist (a warehouse that has not applied migration 112).
-#}
{%- if execute -%}
    {%- set grant_sql -%}
do $grant_reader$
begin
    if exists (select 1 from pg_roles where rolname = 'public_reader') then
        execute 'grant select on table public.' || quote_ident('{{ name }}') || ' to public_reader';
    end if;
end
$grant_reader$;
    {%- endset -%}
    {%- do run_query(grant_sql) -%}
{%- endif -%}
{%- endmacro %}
