---
title: Linking officials to their government
description: How each local official in person_government is matched to a city, town, county or school district, and what stays unlinked.
---

# Linking officials to their government

`person_government.jurisdiction_id` says which government a local official serves. The officials' sources give only a
place name ("City of Reno", "Lincoln Government", "Abbott ISD"), so the model matches that name to `jurisdictions`
(#4479). Officials here are public officeholders; no resident is matched.

## The rules

1. Only offices `government`, `county` and `school_board` are matched. State offices and legislature committees have no
   local government, so both match columns are empty.
2. The state and the kind of government must agree: `county` to a county, `school_board` to a school district,
   `government` to a city or town, or to a county when the name ends in "County".
3. Only places that are governments count (`is_government`). The census also lists areas with no government of their own.
4. Names are compared after `normalize_jurisdiction_label_for_match`, with "St", "Mt", "ISD" and "CISD" spelled out.
5. When several governments fit, the first tie-break that leaves one wins. Otherwise the official stays unlinked.

| `jurisdiction_match_method` | Meaning | Confidence |
|---|---|---|
| `state_and_name` | The only government of that kind and name in the state | 0.95 |
| `state_and_exact_name` | Several share the name; one matches it exactly ("Calumet City") | 0.90 |
| `state_name_and_place_type` | A city and a town share the name. In Vermont the source's "Town of", "City of" or "Village of" decides. In IL, KS, MI, MN, ND, NE, NY, OH, PA and WI townships (or New York towns) have no mayor, so a mayor is the city's | 0.90 |
| `unmatched_several_places` | More than one fits (Texas has two cities named Reno) | none |
| `unmatched_no_such_place` | No government of that kind has the name | none |

The confidence is a fixed grade for the rule used, not a measured error rate.

## Where it stood on December 23, 2026

Measured with the new query on the local warehouse: 54,167 of 58,282 local officials linked. Before, 626 rows of the
whole table had a link, because the table had not been rebuilt since most local officials were loaded.

| Office | Linked | Several places fit | No such place |
|---|---|---|---|
| `government` | 40,598 | 60 | 1,287 |
| `county` | 5,949 | 0 | 37 |
| `school_board` | 7,620 | 145 | 2,586 |

Most of what is left is school names that differ from the census name ("Chicopee Public Schools") and Texas community
colleges, which aren't school districts. To see the current list by reason:

```sql
select office, jurisdiction_match_method, state_code, jurisdiction, count(*)
from gold.person_government
where jurisdiction_match_method like 'unmatched%'
group by 1, 2, 3, 4
order by 5 desc;
```

The two match columns are in `gold` only; the public view does not carry them.

The test `assert_person_government_link_fits_4479` checks that every link stays in the same state and kind of
government. City council district maps and the district lookup are still open on #4479.
