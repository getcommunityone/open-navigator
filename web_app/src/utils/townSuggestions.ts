// The towns a search box offers as the reader types (#5568): by name ("tusca", "Auburn, A") or by ZIP. Choosing one opens
// that town's page. Names come from the place search and ZIPs from the ZIP lookup; nothing is guessed, and a ZIP we don't
// know offers no town (#5522).
import api from '../lib/api'
import { expandStateName } from './formatters'
import { typedZip } from './findMyTown'
import type { PanelOption } from './searchPanel'
import { STATE_CODE_TO_NAME, STATE_NAME_TO_CODE } from './stateMapping'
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
  const [{ data }, communities] = await Promise.all([
    api.get('/search/', {
      params: {
        q: typed.trim(),
        types: 'jurisdictions',
        jurisdiction_levels: 'city,town,county',
        name_starts: 'true',
        per_type: 'true',
        limit,
      },
    }),
    fetchCommunities(typed),
  ])
  return withCommunities(townsFromSearch(data?.results?.jurisdictions ?? []), communities, typed, limit)
}

/** A place with a post office and no government of its own, as `/api/lookup/community` returns it (#5825). */
interface CommunityRow {
  name: string
  state_code: string
  state?: string | null
  jurisdiction_id: string
  government: string
}

export const COMMUNITY = 'Community'

/** Buhl, Alabama has no town government, so it opens its county's page and says so. None when the lookup fails: towns still show. */
async function fetchCommunities(typed: string): Promise<PanelOption[]> {
  try {
    const { data } = await api.get('/lookup/community', { params: { q: typed.trim(), limit: TOWNS_OFFERED } })
    return ((data?.items ?? []) as CommunityRow[]).map((c) => ({
      label: `${c.name}, ${c.state_code}`,
      detail: `Community in ${[c.government, c.state].filter(Boolean).join(', ')}`,
      icon: 'town' as const,
      url: townPath(c.jurisdiction_id),
      kind: COMMUNITY,
    }))
  } catch {
    return []
  }
}

/** Towns first, then communities. A community named exactly as typed is always offered, however many towns start the same. */
function withCommunities(towns: PanelOption[], communities: PanelOption[], typed: string, limit: number): PanelOption[] {
  const named = townsNamed(typed, communities)
  const rest = communities.filter((c) => !named.includes(c))
  const namedTowns = townsNamed(typed, towns)
  const otherTowns = towns.filter((t) => !namedTowns.includes(t))
  return [...namedTowns, ...named, ...otherTowns, ...rest].slice(0, Math.max(limit, namedTowns.length + named.length))
}

/** How long Enter waits for the towns before it searches the words instead. */
const TOWN_WAIT_MS = 4000

const plain = (s: string) => s.toLowerCase().replace(/[’']/g, '').replace(/[.,]/g, ' ').replace(/\s+/g, ' ').trim()
const STATE_ENDINGS: readonly (readonly [string, string])[] = [
  ...Object.entries(STATE_NAME_TO_CODE).map(([name, code]) => [plain(name), code] as const),
  ...Object.keys(STATE_CODE_TO_NAME).map((code) => [code.toLowerCase(), code] as const),
].sort((a, b) => b[0].length - a[0].length) // "west virginia" before "virginia"

/** The town and the state in words that name both: "Stockbridge, GA", "stockbridge georgia". Null without a state. */
export function typedTownAndState(typed: string): { name: string; state: string } | null {
  const words = plain(typed)
  for (const [ending, state] of STATE_ENDINGS) {
    if (words.endsWith(` ${ending}`)) return { name: words.slice(0, -ending.length - 1), state }
  }
  return null
}

/** The towns whose whole name is what was typed, with or without its state. A town that only starts with it is not one. */
export function townsNamed(typed: string, towns: readonly PanelOption[]): PanelOption[] {
  const asked = typedTownAndState(typed)
  return towns.filter((t) => {
    const at = t.label.lastIndexOf(', ')
    const name = plain(at < 0 ? t.label : t.label.slice(0, at))
    return name === plain(typed) || (asked !== null && name === asked.name && t.label.slice(at + 2) === asked.state)
  })
}

/** The one town that words with a state name, so Enter opens its page (#5806). A name alone may be several towns, or a topic. */
export function namedTown(typed: string, towns: readonly PanelOption[]): PanelOption | null {
  return typedTownAndState(typed) ? (townsNamed(typed, towns)[0] ?? null) : null
}

/** What Enter asks before it searches: the town the words name, or null when they name none or the lookup fails or is slow. */
export async function townToOpen(typed: string, look: (typed: string) => Promise<PanelOption[]>): Promise<PanelOption | null> {
  if (!mayNameTown(typed) || !typedTownAndState(typed)) return null
  const late = new Promise<PanelOption[]>((done) => setTimeout(() => done([]), TOWN_WAIT_MS))
  return namedTown(typed, await Promise.race([look(typed).catch(() => []), late]))
}
