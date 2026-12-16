{#
    The bronze tables of ballot-measure locations (#2110), created empty when missing so
    stg_ballot_location__validation and ballot_measure_location still build before the first load.
    ingestion.ballot_locations.load_bronze creates the same tables with the same columns
    (packages/ingestion/src/ingestion/ballot_locations/load_bronze.py, CREATE_*_SQL); keep the two in step.
#}
{% macro ensure_ballot_location_tables() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_ballot_location_candidate (
    scope          text not null,
    url            text not null,
    rank           integer not null,
    score          double precision,
    page_score     double precision,
    link_score     double precision,
    depth          integer,
    found_at       timestamptz,
    source_file    text,
    ingestion_date timestamptz default now(),
    primary key (scope, url)
);
create table if not exists bronze.bronze_ballot_location_validation (
    scope          text not null,
    measure_key    text not null,
    title          text,
    label          text,
    election_year  integer,
    matched        boolean not null,
    url            text,
    how            text,
    passage        text,
    chosen_url     text,
    passes_bar     boolean not null,
    bar            double precision,
    checked_at     timestamptz,
    source_file    text,
    ingestion_date timestamptz default now(),
    primary key (scope, measure_key)
)
{%- endmacro %}
