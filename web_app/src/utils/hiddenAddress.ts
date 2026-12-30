/**
 * How a served text shows that a home's address was taken out (#5560). A decision says it in words ("a home in Census block
 * group 2, tract 125.02", "a home (address not shown)"), from `core_lib/privacy/home_area.py`; a quote keeps the bracket.
 * When the area gets another name (the dbt macro `block_group_name`), add it here.
 */
export const HIDDEN_ADDRESS = /\(address removed\)|\baddress(?:es)? \(?not shown\)|\bin Census block group \d/i
