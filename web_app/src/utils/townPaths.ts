// The addresses and sections of the Your town pages (#4204), in the owner's site map order (section 4).

/** A town's page: its front page, or one of its sections. */
export function townPath(jurisdictionId: string, section?: TownSection): string {
  const base = `/jurisdiction/${encodeURIComponent(jurisdictionId)}`
  return section ? `${base}/${section}` : base
}

export type TownSection = 'meetings' | 'government' | 'money' | 'community' | 'events' | 'news' | 'schools' | 'public-safety'

const TOWN_SECTIONS: readonly TownSection[] = [
  'meetings',
  'government',
  'money',
  'community',
  'events',
  'news',
  'schools',
  'public-safety',
]

/** `value` as a town section, or undefined when it names none (an old or mistyped `?tab=`). */
export function asTownSection(value: string | null | undefined): TownSection | undefined {
  return TOWN_SECTIONS.find((s) => s === value)
}

/**
 * Where a town picked in the header goes from `pathname` (#4561, #4619). On a town page (`/jurisdiction/<id>` or one of its
 * tabs) or a weekly edition (`/this-week/<id>` or `/this-week/<id>/<week>`), the pick opens the picked town, on the same
 * tab (or its latest weekly edition), through `/your-town`, which finds the town's page. Anywhere else it returns null and
 * the pick sets `?state=&city=` in place.
 */
export function townPickPath(pathname: string, loc: { state?: string | null; city?: string | null }): string | null {
  const townMatch = /^\/jurisdiction\/[^/]+(?:\/([^/]+))?\/?$/.exec(pathname)
  const weekMatch = townMatch ? null : /^\/this-week\/[^/]+(?:\/[^/]+)?\/?$/.exec(pathname)
  if (!townMatch && !weekMatch) return null
  const q = new URLSearchParams()
  const state = (loc.state ?? '').trim().toUpperCase()
  const city = (loc.city ?? '').trim()
  if (state) q.set('state', state)
  if (state && city) q.set('city', city)
  const tab = weekMatch ? 'weekly' : asTownSection(townMatch?.[1])
  if (tab) q.set('tab', tab)
  const qs = q.toString()
  return `/your-town${qs ? `?${qs}` : ''}`
}

/** The same tab of another town (#5524): from a weekly edition, that town's latest one. */
export function sameTabPath(pathname: string, jurisdictionId: string): string {
  if (/^\/this-week\//.test(pathname)) return `/this-week/${encodeURIComponent(jurisdictionId)}`
  return townPath(jurisdictionId, asTownSection(/^\/jurisdiction\/[^/]+\/([^/]+)/.exec(pathname)?.[1]))
}

export interface TownTab {
  key: 'front' | TownSection | 'weekly'
  label: string
  to: string
  /** Match the address exactly (the front page is the start of every other address). */
  end?: boolean
  /** Kept in the More list, so the strip stays short enough to scan (#5765). */
  more: boolean
}

/** The sections behind More (#5765): each keeps its own address. */
const IN_MORE: ReadonlySet<TownTab['key']> = new Set(['schools', 'public-safety', 'community', 'weekly'])

/**
 * The tabs a town shows. News shows only when we hold a story about the town (#4219, #5628), Events only when it has
 * upcoming ones (#4223), Schools only when it has public schools on file (#4221), and Public Safety only when it has a fire,
 * EMS or police station on file (#4225). The site map also names Public Notices: it is added here once we hold records for
 * it, so no tab opens an empty page.
 */
export function townTabs(
  jurisdictionId: string,
  {
    weekly = true,
    events = false,
    news = false,
    schools = false,
    publicSafety = false,
  }: { weekly?: boolean; events?: boolean; news?: boolean; schools?: boolean; publicSafety?: boolean } = {},
): TownTab[] {
  const tabs: Omit<TownTab, 'more'>[] = [
    { key: 'front', label: 'Front Page', to: townPath(jurisdictionId), end: true },
    { key: 'news', label: 'News', to: townPath(jurisdictionId, 'news') },
    { key: 'meetings', label: 'Meetings', to: townPath(jurisdictionId, 'meetings') },
    { key: 'government', label: 'Government', to: townPath(jurisdictionId, 'government') },
    { key: 'events', label: 'Events', to: townPath(jurisdictionId, 'events') },
    { key: 'money', label: 'Taxes', to: townPath(jurisdictionId, 'money') },
    { key: 'schools', label: 'Schools', to: townPath(jurisdictionId, 'schools') },
    { key: 'public-safety', label: 'Public Safety', to: townPath(jurisdictionId, 'public-safety') },
    { key: 'community', label: 'Community', to: townPath(jurisdictionId, 'community') },
    { key: 'weekly', label: 'Our Town Weekly', to: `/this-week/${encodeURIComponent(jurisdictionId)}` },
  ]
  return tabs.filter(
    (t) =>
      (t.key !== 'weekly' || weekly) &&
      (t.key !== 'events' || events) &&
      (t.key !== 'news' || news) &&
      (t.key !== 'schools' || schools) &&
      (t.key !== 'public-safety' || publicSafety),
  ).map((t) => ({ ...t, more: IN_MORE.has(t.key) }))
}

export interface Crumb {
  label: string
  /** Null for the place the page is about. */
  to: string | null
}

/** State / County / City, as far as the record goes: a county page stops at the county, and an unknown county is left out. */
export function townCrumbs(place: {
  name: string
  jurisdiction_type: string
  state_code?: string | null
  state?: string | null
  county_name?: string | null
  county_geoid?: string | null
}): Crumb[] {
  const crumbs: Crumb[] = []
  if (place.state && place.state_code && place.jurisdiction_type !== 'state')
    crumbs.push({ label: place.state, to: `/jurisdictions?state=${encodeURIComponent(place.state_code)}` })
  if (place.county_name && place.jurisdiction_type !== 'county')
    crumbs.push({ label: place.county_name, to: place.county_geoid ? townPath(place.county_geoid) : null })
  crumbs.push({ label: place.name, to: null })
  return crumbs
}

/** "Wednesday, December 16". */
export function mastheadDate(d: Date): string {
  return d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' })
}

/** "Thursday, December 17 • Tuscaloosa County, AL", as far as the record goes: a county or state page names no county. */
export function townDateline(
  place: { jurisdiction_type: string; state_code?: string | null; state?: string | null; county_name?: string | null },
  d: Date,
): string {
  const county = place.jurisdiction_type === 'county' || place.jurisdiction_type === 'state' ? null : place.county_name
  const state = place.jurisdiction_type === 'state' ? null : county ? place.state_code : place.state
  const where = [county, state].filter(Boolean).join(', ')
  return where ? `${mastheadDate(d)} • ${where}` : mastheadDate(d)
}

/** "January 13, 2026" for an ISO date; the text itself when it isn't one. */
export function shortDate(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })
}

/** Readable fallback heading from a route `jurisdictionId` while the place record loads (e.g. "tuscaloosa_al_01125" -> "Our Town: Tuscaloosa"). */
export function townPlaceholderTitle(jurisdictionId: string): string {
  let raw = ''
  try {
    raw = decodeURIComponent(jurisdictionId || '').trim()
  } catch {
    raw = (jurisdictionId || '').trim()
  }
  if (!raw || /^\d+$/.test(raw)) return 'Our Town'
  const name = raw
    .replace(/_\d+$/, '')
    .replace(/_[a-z]{2}$/i, '')
    .replace(/[_-]+/g, ' ')
    .trim()
  if (!name) return 'Our Town'
  const titled = name.replace(/\b[a-z]/g, (c) => c.toUpperCase())
  return `Our Town: ${titled}`
}
