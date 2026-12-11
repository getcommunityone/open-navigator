{#
    The bronze tables of pasted Google News results (#3199), created empty when missing so stg_news_paste_story and
    news_story still build in a warehouse where no one has pasted yet. The admin API creates the same tables with the
    same columns (packages/ingestion/src/ingestion/news/paste_store.py, DDL); keep the two in step.
#}
{% macro ensure_news_paste_tables() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_news_paste (
    paste_id    bigserial   primary key,
    pasted_at   timestamptz not null default now(),
    pasted_by   text,
    topic_slug  text        not null,
    state_code  text        not null,
    query       text,
    raw_text    text        not null
);
create table if not exists bronze.bronze_news_paste_story (
    paste_story_id     text        primary key,
    paste_id           bigint      not null references bronze.bronze_news_paste (paste_id),
    position           int         not null,
    topic_slug         text        not null,
    state_code         text        not null,
    publisher          text,
    title              text        not null,
    snippet            text,
    age_text           text,
    story_at           timestamptz,
    story_at_precision text,
    jurisdiction_id    text,
    place_match        text,
    place_field        text,
    url                text        not null,
    url_kind           text        not null default 'search',
    saved_at           timestamptz not null default now()
)
{%- endmacro %}
