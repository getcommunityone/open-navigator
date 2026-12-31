{#
    The two bronze tables of mayors from the U.S. Conference of Mayors (#5906, #5913), created empty when missing so
    contact_official builds in a warehouse where neither was loaded. ingestion.uscm.mayors and
    scrapers.uscm.election_winners make the same tables with the same columns (their CREATE statements); keep them in step.
#}
{% macro ensure_uscm_tables() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_jurisdictions_municipalities_uscm (
    state_code           varchar(2) not null,
    municipality_name    varchar(255) not null,
    mayor_name           varchar(255),
    population           integer,
    mayor_photo_url      text,
    city_website         varchar(500),
    bio_url              varchar(500),
    next_election_raw    varchar(255),
    phone                varchar(80),
    email                varchar(255),
    search_term_used     varchar(120),
    source_url           varchar(500),
    scraped_at           timestamptz,
    raw_json             jsonb,
    ingestion_date       timestamptz default now(),
    primary key (state_code, municipality_name)
);
create table if not exists bronze.bronze_uscm_mayor_election (
    state_code        text not null,
    municipality_name text not null,
    election_date     date not null,
    current_mayor_raw text,
    winner_raw        text,
    source_url        text not null,
    copied_at         timestamptz not null,
    fetched_at        timestamptz not null default now(),
    primary key (state_code, municipality_name, election_date)
)
{%- endmacro %}
