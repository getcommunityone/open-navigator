{#
    The two bronze tables of officials read from government websites (#3052), created empty when missing so
    contact_official builds in a warehouse where the reader hasn't run. python -m scrapers.officials.read_pages makes the
    same tables with the same columns (CREATE_TABLE_SQL in read_pages.py, CREATE_READ_SQL in crawl.py); keep them in step.
#}
{% macro ensure_official_page_tables() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_official_page_person (
    jurisdiction_id text not null,
    source_url      text not null,
    full_name       text not null,
    title           text,
    office          text,
    email           text,
    phone           text,
    extractor       text not null,
    fetched_at      timestamptz not null,
    constraint bronze_official_page_person_pkey primary key (jurisdiction_id, source_url, full_name)
);
create table if not exists bronze.bronze_official_page_read (
    jurisdiction_id text not null,
    source_url      text not null,
    outcome         text not null,
    body_heading    text,
    members_found   integer not null default 0,
    detail          text,
    fetched_at      timestamptz not null,
    constraint bronze_official_page_read_pkey primary key (jurisdiction_id, source_url)
)
{%- endmacro %}
