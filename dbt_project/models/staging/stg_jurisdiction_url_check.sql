{#- The bronze history table is created by the first ``python -m ingestion.jurisdiction_urls.check`` run. Until it
    exists this model reads an empty, typed stand-in, so a build never fails on a warehouse that hasn't run a check. -#}
{%- set check_rel = load_relation(source('bronze', 'bronze_jurisdiction_url_check')) if execute else none -%}

/*
    Staging (#2537): every website URL check, typed. GRAIN: one row per (jurisdiction_id, url, checked_at), the bronze
    PK. is_working is true for a 2xx or 3xx final status with no error; robots (disallowed, not fetched) and
    host_blocked (a 403/429 earlier in the run stopped the host) are neither working nor broken: is_checked is false.
*/

with src as (
{%- if check_rel is not none or not execute %}
    select
        jurisdiction_id, url, checked_at, status_code, final_url, error, source
    from {{ source('bronze', 'bronze_jurisdiction_url_check') }}
{%- else %}
    select
        null::text as jurisdiction_id, null::text as url, null::timestamptz as checked_at,
        null::integer as status_code, null::text as final_url, null::text as error, null::text as source
    where false
{%- endif %}
)

select
    btrim(jurisdiction_id)::text                                    as jurisdiction_id,
    btrim(url)::text                                                as url,
    checked_at::timestamptz                                         as checked_at,
    status_code::integer                                            as status_code,
    nullif(btrim(final_url), '')::text                              as final_url,
    nullif(btrim(error), '')::text                                  as error,
    nullif(btrim(source), '')::text                                 as source,
    (coalesce(error, '') not in ('robots', 'host_blocked'))         as is_checked,
    (status_code between 200 and 399 and nullif(btrim(error), '') is null) as is_working
from src
where jurisdiction_id is not null
  and url is not null
  and checked_at is not null
