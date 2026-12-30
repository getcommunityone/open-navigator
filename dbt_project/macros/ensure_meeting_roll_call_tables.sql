{#
    The two bronze tables of votes read from a clerk's meeting record (#5632, #3299), created empty when missing so the
    roll call models build in a warehouse where the reader hasn't run. python -m ingestion.meetings.clerk_record makes the
    same tables with the same columns (ITEM_DDL there, DDL in ingestion/meetings/roll_call.py); keep them in step.
#}
{% macro ensure_meeting_roll_call_tables() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_meeting_roll_call_item (
    meeting_key     text        not null,
    item_key        text        not null,
    jurisdiction_id text        not null,
    state_code      text,
    body_name       text        not null,
    meeting_date    date        not null,
    item_title      text        not null,
    item_text       text        not null,
    result          text        not null,
    yes_count       integer,
    no_count        integer,
    names_known     boolean     not null,
    source_url      text        not null,
    reader_version  integer     not null,
    fetched_at      timestamptz not null,
    primary key (meeting_key, item_key)
);
create table if not exists bronze.bronze_meeting_roll_call (
    meeting_key   text        not null,
    item_key      text        not null,
    official_name text        not null,
    vote          text        not null check (vote in ('yes', 'no', 'abstain', 'absent', 'recused')),
    basis         text        not null,
    source_url    text,
    fetched_at    timestamptz not null,
    primary key (meeting_key, item_key, official_name)
)
{%- endmacro %}
