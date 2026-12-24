{{ config(materialized='view') }}

/*
    Staging: HUD's "Homeless Referral Contact" for each Continuum of Care (#2355). One row per CoC code in the newest load.
    Source: bronze.bronze_hud_coc_contact (python -m ingestion.hud.continuum_of_care).

    The office is what a reader needs, so the staff member's name stays in bronze. An address at a personal mail service
    is left out too: it is somebody's own mailbox, not the office's.
*/

select
    coc_code::text                                  as coc_code,
    nullif(btrim(title), '')::text                  as contact_title,
    nullif(btrim(phone), '')::text                  as contact_phone,
    nullif(btrim(phone_ext), '')::text              as contact_phone_ext,
    case
        when email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then null
        when lower(email) ~ '@(gmail|googlemail|yahoo|ymail|hotmail|outlook|live|msn|aol|icloud|me|comcast|att|sbcglobal|bellsouth|verizon|cox|charter|protonmail|proton)\.[a-z.]+$' then null
        else lower(btrim(email))
    end::text                                       as contact_email,
    case when contact_year ~ '^\d{4}$' then contact_year::integer end as contact_year,
    source_url::text                                as source_url
from {{ source('bronze', 'bronze_hud_coc_contact') }}
where loaded_at = (select max(loaded_at) from {{ source('bronze', 'bronze_hud_coc_contact') }})
