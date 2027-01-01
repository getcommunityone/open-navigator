{#
    The still frames of Reels clips on a city's own portal (#6055), created empty when missing so reel_still builds in a
    warehouse where the reader hasn't run. python -m ingestion.meetings.reel_stills makes the same table (DDL there); keep
    them in step.
#}
{% macro ensure_reel_still_table() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_reel_still (
    media_url     text        not null,
    start_seconds numeric     not null,
    jpeg          bytea,
    width         integer,
    height        integer,
    fetched_at    timestamptz not null default now(),
    primary key (media_url, start_seconds)
);
{%- endmacro %}
