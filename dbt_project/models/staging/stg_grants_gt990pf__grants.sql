{{ config(materialized='view') }}

/*
    Staging: GivingTuesday 990-PF Part XV grants paid (1 row per grant line).

    Reads bronze.bronze_990pf_grants, landed by
    ingestion.givingtuesday.load --datamart pf_grants (990PFPart14Grants3A
    datamart, the three most recent tax years). Same output shape as
    stg_grants_gt990__schedule_i so the `grant` mart can union the two, plus
    grantee_state (full name, next to grantee_state_code) per CLAUDE.md naming.

    Source -> staging column map:
      filerein -> grantor_ein; filername1 + filername2 -> grantor_name;
      sigocpyrbnbn1 + sigocpyrbnbn2 -> grantee_name; sigocpyrfaci -> grantee_city;
      sigocpyrfapo -> grantee_state_code; sigocpyrfapc -> grantee_zip (ZIP5);
      sigocpyrfsta (recipient foundation status, e.g. PUBLIC CHARITY) -> irc_section;
      sigocpyamoun -> cash_grant_amount; sigocpypogoc -> purpose; url -> source_url.
    Form 990-PF lists no recipient EIN, no non-cash assistance and no valuation
    method, so grantee_ein / noncash_* / valuation_method are NULL here.
    taxyear is cast to integer (Calendar-Years rule); amounts to numeric.
*/

with

source as (
    select * from {{ source('bronze', 'bronze_990pf_grants') }}
),

renamed as (
    select
        nullif(trim(filerein), '')                                          as grantor_ein,
        cast(taxyear as integer)                                            as tax_year,
        nullif(trim(concat_ws(' ', nullif(trim(filername1), ''),
                                   nullif(trim(filername2), ''))), '')      as grantor_name,
        nullif(trim(concat_ws(' ', nullif(trim(sigocpyrbnbn1), ''),
                                   nullif(trim(sigocpyrbnbn2), ''))), '')   as grantee_name,
        cast(null as text)                                                  as grantee_ein,
        nullif(trim(sigocpyrfaci), '')                                      as grantee_city,
        case when upper(trim(sigocpyrfapo)) ~ '^[A-Z]{2}$'
             then upper(trim(sigocpyrfapo)) end                             as grantee_state_code,
        case when regexp_replace(sigocpyrfapc, '[^0-9]', '', 'g') ~ '^[0-9]{5}'
             then left(regexp_replace(sigocpyrfapc, '[^0-9]', '', 'g'), 5)
             end                                                            as grantee_zip,
        nullif(trim(sigocpyrfsta), '')                                      as irc_section,
        case when trim(sigocpyamoun) ~ '^-?[0-9]+(\.[0-9]+)?$'
             then cast(trim(sigocpyamoun) as numeric) end                   as cash_grant_amount,
        cast(null as numeric)                                               as noncash_assistance_amount,
        cast(null as text)                                                  as valuation_method,
        cast(null as text)                                                  as noncash_description,
        nullif(trim(sigocpypogoc), '')                                      as purpose,
        nullif(trim(url), '')                                               as source_url
    from source
),

filtered as (
    select *
    from renamed
    where grantor_ein is not null
      and length(grantor_ein) >= 9
      and grantee_name is not null
),

final as (
    select
        *,
        ({{ state_code_to_name('grantee_state_code') }})::text as grantee_state,
        {{ is_same_charity('grantor_name', 'grantee_name') }} as is_same_charity_transfer
    from filtered
)

select * from final
