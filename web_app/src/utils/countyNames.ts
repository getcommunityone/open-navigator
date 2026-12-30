// What a county is called on a map, in a picker and in a list (#5597). Pure: the shapes' own names are passed in.

/** Cities that belong to no county, by their 5-digit code. Virginia's are every code from 51510 up. */
const CITIES = new Set(['24510', '29510', '32510'])
const isCity = (geoid: string) => CITIES.has(geoid) || (geoid.startsWith('51') && Number(geoid) >= 51510)
const SAYS_WHAT_IT_IS = /\b(county|parish|borough|census area|municipality|municipio|planning region)$/i

/**
 * "Chilton County", "Orleans Parish", "Richmond city" beside "Richmond County". Alaska's, Puerto Rico's and the District
 * of Columbia's go by their name alone: they are not counties, and the shapes don't say what each one is.
 */
export function countyTitle(name: string, geoid: string): string {
  if (SAYS_WHAT_IT_IS.test(name)) return name
  if (isCity(geoid)) return / city$/i.test(name) ? name : `${name} city`
  const state = geoid.slice(0, 2)
  if (state === '02' || state === '11' || state === '72') return name
  return `${name} ${state === '22' ? 'Parish' : 'County'}`
}

const NOUNS: Record<string, string> = {
  '02': 'boroughs and census areas',
  '22': 'parishes',
  '24': 'counties and Baltimore city',
  '29': 'counties and St. Louis city',
  '51': 'counties and cities',
  '72': 'municipios',
}

/** What a state's counties are called together: "parishes" in Louisiana. */
export const countiesNoun = (stateFips: string | null | undefined): string => NOUNS[stateFips ?? ''] ?? 'counties'
