---
title: "Governing body names"
description: "Where the name of each county, city, town and school district's main governing body comes from, and the seed of usual names used when no record gives one."
tags: [governing-bodies, census, civicpatch, seed]
---

# Governing body names

Every county, city, town and school district with a government of its own has one main governing body in
`public.governing_body` (`is_primary = true`), even when we hold none of its meetings
([#2536](https://github.com/getcommunityone/open-navigator/issues/2536)). A Census community with no government, such as
Hawk Run, PA, gets none: `jurisdictions.governing_jurisdiction_id` says who governs it. Census placeholder districts
("School District Not Defined") get none either.

## Where the name comes from

`name_source` says which of three places gave the name. The first that has one wins.

| `name_source` | Meaning |
|---|---|
| `observed` | The name most of the body's own meetings use |
| `source` | A named source: [CivicPatch](civicpatch.md) (CC0), a Legistar roster, or OpenStates for state chambers |
| `default` | The usual name for its state and type, from the seed below. We have not confirmed it for this place |

A school board's name is never `observed`: the title rules turn every spelling into "Board of Education", so the name
comes from CivicPatch or the seed.

`sources` is empty for a body no meeting, roster or source names. The API leaves those bodies out of a place's list, and
`coverage_daily` doesn't count them. A body we do show under a default name says "Usual name for this kind of body. We
have not confirmed it here."

## CivicPatch names

`int_governing_body__source_name` reads organizations such as "Louise Board of Aldermen", takes off the place's name,
and keeps the rest only when it is, in full, the name of a main governing body. It matches on state, kind and name, and
only when exactly one of our places has that name. Texas has two Northside districts, so neither is matched.

## The seed

`dbt_project/seeds/governing_body_default_names.csv` has one row per state, jurisdiction type and form of government
(`city`, `town`, `village` or `borough` for an incorporated place; empty for any). `US` covers every state without its own
row. `name_basis` says where each usual name comes from:

| `name_basis` | Source |
|---|---|
| `census_2022` | Census Bureau, [Individual State Descriptions: 2022](https://www.census.gov/content/dam/Census/library/publications/2024/econ/2022ISD.pdf) (April 2024, public domain) |
| `civicpatch` | The name CivicPatch gives most such bodies in the state |
| `observed` | The name most such bodies use in the meetings we hold |
| `generic` | A neutral label, such as "Parish Governing Body", because names vary in the state or we have no source |

The Census report gives one usual name with exceptions for some states. For example, Pennsylvania's first-class townships
have a board of commissioners, not supervisors; some Nebraska counties have supervisors; and home rule counties in Ohio and
Washington have a county council. The seed holds the usual name only, which is one more reason a default is never shown as
confirmed.

To correct a name, edit the seed and rebuild `governing_body_default_names` and `governing_body`.

## Checks

- `assert_one_primary_governing_body_2536`: every government has exactly one main body.
- `tests/test_governing_body_default_names_2536.py`: one name per state, type and form, and a fallback for every type.
