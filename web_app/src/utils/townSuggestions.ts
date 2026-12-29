// The towns a search box offers as the reader types (#5568): by name ("tusca", "Auburn, A") or by ZIP. Choosing one opens
// that town's page. Names come from the place search and ZIPs from the ZIP lookup; nothing is guessed, and a ZIP we don't
// know offers no town (#5522).
import api from '../lib/api'
import { expandStateName } from './formatters'
import { typedZip } from './findMyTown'
import type { PanelOption } from './searchPanel'
import { townPath } from './townPaths'
import { fetchZipLookup, isUnincorporated, type ZipLookup } from './zipLookup'

/** How many towns the box offers for a name; the search itself lists the rest. */
export const TOWNS_OFFERED = 5

/** A place as `/api/search?types=jurisdictions` returns it. */
export interface PlaceRow {
  title: string
  metadata?: {
    jurisdiction_id?: string | null
    type?: string | null
    county?: string | null
    state?: string | null
    state_code?: string | null
    /** False for a community or a Census area with no government of its own. */
    is_government?: boolean | null
    /** The Census's code for what an incorporated place is. */
    lsad?: string | null
  } | null
}

// The Census calls the governing parts of a county towns in these states and townships in the others.
const TOWN_STATES = new Set(['CT', 'MA', 'ME', 'NH', 'NY', 'RI', 'VT', 'WI'])

// What the Census calls an incorporated place that isn't a city; our data files them all as "city".
const LSAD_KINDS: Record<string, string> = { '21': 'Borough', '35': 'Township', '37': 'Municipality', '43': 'Town', '47': 'Village' }

/** "City", "Village", "Town", "Township", "County"… for a place type. */
export function placeKind(type: string | null | undefined, stateCode: string | null | undefined, lsad?: string | null): string {
  if (type === 'town') return TOWN_STATES.has(stateCode ?? '') ? 'Town' : 'Township'
  if (type === 'city') return LSAD_KINDS[lsad ?? ''] ?? 'City'
  if (!type) return 'Place'
  return type.charAt(0).toUpperCase() + type.slice(1).replace(/_/g, ' ')
}

/** "City in Lee County, Alabama": tells apart the places that share a name. */
export function placeLine(row: PlaceRow): string {
  const m = row.metadata ?? {}
  const state = m.state || (m.state_code ? expandStateName(m.state_code) || m.state_code : '')
  // Neither a county nor a city that is its own county (Washington, DC) is inside itself.
  const county = m.type === 'county' || m.county === state ? '' : m.county
  const inside = [county, state].filter(Boolean).join(', ')
  // Kendall, FL has 78,000 people and no city government: it is a community, never a "City".
  const kind = m.is_government !== false || (m.type !== 'town' && m.type !== 'city') ? placeKind(m.type, m.state_code, m.lsad)
    : m.type === 'town' ? 'Census area' : 'Community'
  return `${kind}${inside ? ` in ${inside}` : ''}`
}

export function townsFromSearch(rows: readonly PlaceRow[]): PanelOption[] {
  return rows.flatMap((r) => {
    const m = r.metadata
    if (!m?.jurisdiction_id) return []
    // "Nashville (Metro Nashville and Davidson County)" is cut off on a phone before its state, so the everyday name shows.
    const name = r.title.split(' (')[0]
    return [{
      label: m.state_code ? `${name}, ${m.state_code}` : name,
      detail: placeLine(r),
      icon: 'town' as const,
      url: townPath(m.jurisdiction_id),
      kind: m.type === 'county' ? 'County' : 'Town',
    }]
  })
}

/** Every town a ZIP covers, largest share of its people first; the part outside any city opens its county. */
export function townsFromZip(lookup: ZipLookup): PanelOption[] {
  const places = [
    ...lookup.resolved.filter((r) => r.layer === 'place').map((r) => ({ ...r, label: r.name })),
    ...lookup.questions.filter((q) => q.layer === 'place').flatMap((q) => q.choices.map((c) => ({ ...c, label: c.label || c.name }))),
  ]
  return places.map((p) => {
    const outside = isUnincorporated(p.name)
    const name = p.label.replace(/\s*\(unincorporated\)\s*$/i, '')
    return {
      label: `${outside ? `Outside a city, in ${name}` : name}${p.state_code ? `, ${p.state_code}` : ''}`,
      detail: `ZIP code ${lookup.zip}`,
      icon: 'town',
      url: townPath(p.jurisdiction_id),
      kind: outside ? 'County' : 'Town',
    }
  })
}

/** Whether what's typed can name a town: a whole ZIP, or two letters or more and no other number. */
export function mayNameTown(typed: string): boolean {
  return typedZip(typed) !== null || ((typed.match(/\p{L}/gu)?.length ?? 0) >= 2 && !/\d/.test(typed))
}

export async function fetchTowns(typed: string, limit = TOWNS_OFFERED): Promise<PanelOption[]> {
  const zip = typedZip(typed)
  if (zip) return townsFromZip(await fetchZipLookup(zip))
  const { data } = await api.get('/search/', {
    params: {
      q: typed.trim(),
      types: 'jurisdictions',
      jurisdiction_levels: 'city,town,county',
      name_starts: 'true',
      per_type: 'true',
      limit,
    },
  })
  return townsFromSearch(data?.results?.jurisdictions ?? [])
}
