/** URL <-> census map drill state (#1295): ?state=AL&county=01001&level=county|place|zip. */
import type { DrilldownView } from '../components/CensusDrilldownStage'

export const FIPS2_TO_USPS: Record<string, string> = {
  '01': 'AL', '02': 'AK', '04': 'AZ', '05': 'AR', '06': 'CA', '08': 'CO', '09': 'CT', '10': 'DE',
  '11': 'DC', '12': 'FL', '13': 'GA', '15': 'HI', '16': 'ID', '17': 'IL', '18': 'IN', '19': 'IA',
  '20': 'KS', '21': 'KY', '22': 'LA', '23': 'ME', '24': 'MD', '25': 'MA', '26': 'MI', '27': 'MN',
  '28': 'MS', '29': 'MO', '30': 'MT', '31': 'NE', '32': 'NV', '33': 'NH', '34': 'NJ', '35': 'NM',
  '36': 'NY', '37': 'NC', '38': 'ND', '39': 'OH', '40': 'OK', '41': 'OR', '42': 'PA', '44': 'RI',
  '45': 'SC', '46': 'SD', '47': 'TN', '48': 'TX', '49': 'UT', '50': 'VT', '51': 'VA', '53': 'WA',
  '54': 'WV', '55': 'WI', '56': 'WY', '72': 'PR',
}
export const USPS_TO_FIPS2: Record<string, string> = Object.fromEntries(
  Object.entries(FIPS2_TO_USPS).map(([f, u]) => [u, f]),
)

export type DrillLevel = 'county' | 'place' | 'zip'
const LEVELS: DrillLevel[] = ['county', 'place', 'zip']

export interface DrillState {
  stateFips: string | null
  countyGeoid: string | null
  view: DrilldownView
}

/** Parse and validate; anything invalid is dropped. A county must belong to the state, and a level needs its anchor. */
export function parseDrillParams(sp: URLSearchParams): DrillState {
  const usps = (sp.get('state') || '').toUpperCase()
  const stateFips = USPS_TO_FIPS2[usps] ?? null
  const rawCounty = sp.get('county') || ''
  const countyGeoid = stateFips && /^\d{5}$/.test(rawCounty) && rawCounty.startsWith(stateFips) ? rawCounty : null
  const rawLevel = sp.get('level') || ''
  let level = (LEVELS as string[]).includes(rawLevel) ? (rawLevel as DrillLevel) : null
  if (level && !stateFips) level = null
  if (level === 'county' && !countyGeoid) level = null
  let view: DrilldownView = 'nation'
  if (stateFips) view = level ?? (countyGeoid ? 'county' : 'state')
  return { stateFips, countyGeoid, view }
}

/** Returns a copy of `prev` with state/county/level set or removed; other params are untouched. */
export function applyDrillParams(
  prev: URLSearchParams,
  d: { stateFips: string | null; countyGeoid: string | null; level: DrillLevel | null },
): URLSearchParams {
  const next = new URLSearchParams(prev)
  const usps = d.stateFips ? FIPS2_TO_USPS[d.stateFips] : undefined
  if (usps) next.set('state', usps)
  else next.delete('state')
  if (usps && d.countyGeoid) next.set('county', d.countyGeoid)
  else next.delete('county')
  if (usps && d.level) next.set('level', d.level)
  else next.delete('level')
  return next
}
