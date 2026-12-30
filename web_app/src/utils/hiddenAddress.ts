/**
 * How a served text shows that a home's address was taken out (#5560). A decision says it in words, from
 * `core_lib/privacy/home_area.py`; a quote keeps the bracket. The area's name comes from the dbt model `int_census__home_area`
 * (#5636), and this must recognize every form it writes, so change both together:
 *
 *   a home in the Census block bounded by 6th St, 7th St, 19th Ave and 20th Ave (ZIP 35401)
 *   an address in northeast Springfield near Main St and I-20 (ZIP 35404)
 *   an address in the Springfield area near Main St
 *   a home in Census tract 125.02
 *   a home (address not shown)
 *
 * "Paving in north Springfield" matches too. When in doubt a text counts as one about a home: at worst a quote is held back.
 */
const PART = '(?:central|north(?:east|west)?|south(?:east|west)?|east|west) [A-Z]'
const WHOLE_TOWN = "the [A-Z][\\w.'’-]*(?: (?:[A-Z][\\w.'’-]*|of|the|and|de|la|du))* area\\b|the [A-Z][\\w.'’ -]{0,40} area near [A-Z]"
export const HIDDEN_ADDRESS = new RegExp(
  `\\(address removed\\)|\\b[Aa]ddress(?:es)? \\(?not shown\\)|\\bin (?:the Census block bounded by |Census tract \\d|${PART}|${WHOLE_TOWN})`,
)
