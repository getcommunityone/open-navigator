-- #3073: independent school districts in jurisdictions must have is_government = true,
-- dependent school systems must have is_government = false, no school district may have
-- a null is_government, and elementary/secondary NCES regular districts must be present.
-- Returns rows on failure; passes when empty.

with sd as (
    select jurisdiction_id, geoid, name, state_code, is_government
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'school_district'
),

checks as (
    -- 1. No null is_government on any school district
    select
        'null_is_government' as check_name,
        jurisdiction_id      as detail
    from sd
    where is_government is null

    union all

    -- 2. All-dependent states (MD, NC, AK, HI, DC) must not flag school districts as independent governments
    select
        'dependent_state_marked_government' as check_name,
        state_code || ':' || jurisdiction_id as detail
    from sd
    where state_code in ('MD', 'NC', 'AK', 'HI', 'DC')
      and is_government is true

    union all

    -- 3. At least 11,500 independent school districts must be flagged is_government = true
    select
        'too_few_independent_school_districts' as check_name,
        count(*)::text                         as detail
    from sd
    where is_government is true
    having count(*) < 11500

    union all

    -- 4. Elementary/secondary districts added from NCES directory must be present (total > 13,000)
    select
        'missing_nces_elementary_secondary_districts' as check_name,
        count(*)::text                                as detail
    from sd
    having count(*) < 13000
)

select * from checks
