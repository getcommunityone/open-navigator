// What our maps hold around a reader (#5864), from `POST /api/my-block` (#5848). The words and the picks, apart from the drawing,
// so they are tested without it. Every number is one the API sent; a kind it couldn't read is never shown as none.
import type { components } from '../lib/api.types'

export type MyBlock = components['schemas']['MyBlock']
export type MyBlockItem = components['schemas']['MyBlockItem']
export type MyBlockLevel = components['schemas']['MyBlockLevel']
export type Level = MyBlockLevel['level']
export type Kind = MyBlockItem['kind']

/** The reader's area: sent in the body of the request alone, never in an address, storage or analytics. */
export interface Area {
  block?: string
  block_group?: string
  zip?: string
  /** The town's `jurisdiction_id`. */
  place?: string
}

export interface Group {
  id: string
  /** On its button: "Parking". */
  label: string
  /** In a sentence: "1 park or place to play". */
  one: string
  many: string
  kinds: readonly Kind[]
  color: string
}

const g = (id: string, label: string, one: string, many: string, kinds: Kind[], color: string): Group => ({ id, label, one, many, kinds, color })

/** One thing on the map at a time, in this order. The first with anything on record is the one shown first. */
export const GROUPS: readonly Group[] = [
  g('cameras', 'License plate cameras', 'license plate camera', 'license plate cameras', ['camera'], '#6d28d9'),
  g('data-centers', 'Data centers', 'data center site', 'data center sites', ['data_center'], '#334155'),
  g('parking', 'Parking areas', 'parking area', 'parking areas', ['parking'], '#1d4ed8'),
  g('parks', 'Parks and play', 'park or place to play', 'parks and places to play', ['park', 'playground', 'dog_park', 'nature_reserve', 'sports_field'], '#3f6212'),
  g('biking', 'Biking', 'bike path, lane or rack', 'bike paths, lanes and racks', ['bike_path', 'bike_lane', 'bike_parking'], '#0f766e'),
  g('bus', 'Bus stops', 'bus stop', 'bus stops', ['bus_stop'], '#0369a1'),
  g('charging', 'Car charging', 'car charging place', 'car charging places', ['ev_charging'], '#4d7c0f'),
  g('food', 'Food help', 'place with food help', 'places with food help', ['food'], '#b45309'),
  g('shelter', 'Shelter', 'shelter or housing service', 'shelters and housing services', ['shelter'], '#9d174d'),
  g('health', 'Health care', 'health center', 'health centers', ['health'], '#0e7490'),
  g('jobs', 'Job help', 'job center', 'job centers', ['jobs'], '#7c2d12'),
  g('crashes', 'Fatal crashes', 'fatal crash', 'fatal crashes', ['crash'], '#44403c'),
  g('nonprofits', 'Nonprofits', 'nonprofit', 'nonprofits', ['nonprofit'], '#1e3a8a'),
]

const KIND_WORDS: Record<Kind, [string, string]> = {
  camera: ['License plate camera', 'license plate cameras'], data_center: ['Data center site', 'data center sites'],
  food: ['Food help', 'places with food help'], shelter: ['Shelter or housing service', 'shelters and housing services'],
  health: ['Health center', 'health centers'], jobs: ['Job center', 'job centers'], crash: ['Fatal crash', 'fatal crashes'],
  nonprofit: ['Nonprofit', 'nonprofits'], park: ['Park', 'parks'], playground: ['Playground', 'playgrounds'], dog_park: ['Dog park', 'dog parks'],
  nature_reserve: ['Nature reserve', 'nature reserves'], sports_field: ['Sports field', 'sports fields'], bike_path: ['Bike path', 'bike paths'],
  bike_lane: ['Bike lane', 'bike lanes'], bike_parking: ['Bike rack', 'bike racks'], parking: ['Parking area', 'parking areas'],
  bus_stop: ['Bus stop', 'bus stops'], ev_charging: ['Car charging', 'car charging places'],
}

const n = (v: number) => v.toLocaleString('en-US')
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const lower = (s: string) => s.charAt(0).toLowerCase() + s.slice(1)
const listed = (words: string[]) => (words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`)

/** How many of a group a level holds; null when none of its kinds was read there. */
export function groupCount(level: MyBlockLevel | undefined, group: Group): number | null {
  const read = group.kinds.flatMap((k) => level?.counts?.[k] ?? [])
  return read.length ? read.reduce((a, b) => a + b, 0) : null
}

/** The number on a kind's button. Bike paths come in short pieces, so they are given in miles, not in pieces. */
export function cardWords(group: Group, count: number, level: MyBlockLevel | undefined): { number: string; label: string } {
  if (group.id === 'biking' && level?.bike_miles) return { number: level.bike_miles.toLocaleString('en-US'), label: 'Miles of bike paths and lanes' }
  return { number: n(count), label: count === 1 && group.id !== 'jobs' ? cap(group.one) : group.label }
}

/** The headline of the kind picked: "47 parking areas in your neighborhood". */
export function headline(group: Group, count: number, level: MyBlockLevel, where: string): string {
  if (group.id === 'biking' && level.bike_miles) return `${level.bike_miles.toLocaleString('en-US')} ${level.bike_miles === 1 ? 'mile' : 'miles'} of bike paths and lanes ${where}`
  return `${counted(count, group)} ${where}`
}

export const counted = (count: number, group: Group) => `${n(count)} ${count === 1 ? group.one : group.many}`

export const areaWords = (level: Level, town?: string | null): string =>
  ({ block_group: 'in your neighborhood', tract: 'in your wider neighborhood', zip: 'in your ZIP code', place: town ? `in ${town}` : 'in your town' })[level]

export const levelLabel = (level: Level, town?: string | null): string =>
  ({ block_group: 'Neighborhood', tract: 'Wider neighborhood', zip: 'ZIP code', place: town || 'Your town' })[level]

/** The groups with something on record at a level, and in words the ones with none, the ones known only further out, and the unread. */
export function groupsAt(data: MyBlock, level: MyBlockLevel | undefined) {
  const unread = new Set<Kind>(data.unavailable ?? [])
  const wider = new Set<Kind>(data.wider_only ?? [])
  const out = { here: [] as { group: Group; count: number }[], none: [] as Group[], widerOnly: [] as Group[], unread: [] as Group[] }
  for (const group of GROUPS) {
    const count = groupCount(level, group)
    if (group.kinds.some((k) => unread.has(k))) out.unread.push(group)
    else if (count === null) {
      if (group.kinds.every((k) => wider.has(k))) out.widerOnly.push(group)
    } else if (count === 0) out.none.push(group)
    else out.here.push({ group, count })
  }
  return out
}

export const noneWords = (groups: readonly Group[], where: string): string | null =>
  groups.length ? `None on record ${where}: ${listed(groups.map((x) => lower(x.label)))}.` : null

/** The line under the title: spaces for parking, miles for biking, and what a mixed group is made of. */
export function groupDetail(group: Group, level: MyBlockLevel): string | null {
  if (group.id === 'parking') {
    const areas = level.parking_areas_with_spaces ?? 0
    if (level.parking_spaces == null || areas === 0) return 'The map has no number of spaces for any of them.'
    return `${n(level.parking_spaces)} spaces in the ${n(areas)} ${areas === 1 ? 'area' : 'areas'} where the map has the number.`
  }
  const parts = group.kinds.flatMap((k) => {
    const c = level.counts?.[k] ?? 0
    return c > 0 ? `${n(c)} ${c === 1 ? lower(KIND_WORDS[k][0]) : KIND_WORDS[k][1]}` : []
  })
  if (group.id === 'biking') {
    const racks = level.counts?.bike_parking ?? 0
    return level.bike_miles && racks > 0 ? `And ${n(racks)} ${racks === 1 ? 'bike rack' : 'bike racks'}.` : null
  }
  return group.kinds.length > 1 ? parts.join(' · ') : null
}

/** What isn't on the map, and why; null when all of it is. `items` is what the list was sent, `total` what there is. */
export function mapNote(group: Group, level: MyBlockLevel, total: number, items: readonly MyBlockItem[]): string | null {
  if (group.id === 'nonprofits') return 'Nonprofits are listed by the ZIP code or town of their mailing address, so they are not on the map.'
  const notes: string[] = []
  if (items.length < total) notes.push(`The list and the map have the first ${n(items.length)} of ${n(total)}. Pick a smaller area to see each one.`)
  const loose = group.kinds.reduce((a, k) => a + (level.known_by_town_only?.[k] ?? 0), 0)
  if (loose > 0) notes.push(`${n(loose)} ${loose === 1 ? 'is' : 'are'} known only by ZIP code or town, so ${loose === 1 ? 'it has' : 'they have'} no spot on the map.`)
  return notes.join(' ') || null
}

const SMALL = new Set(['of', 'the', 'and', 'for', 'in', 'at', 'to', 'on', 'a', 'an', 'by'])
const KEEP = new Set(['USA', 'LLC', 'YMCA', 'YWCA', 'NAACP', 'VFW', 'PTA', 'PTO', 'AMVETS', 'II', 'III', 'IV', 'US', 'UA'])

/** A name the source keeps in capitals, as it is usually written. One in mixed case is left alone. */
export function nameCase(name: string): string {
  if (/[a-z]/.test(name) || !/[A-Z]{4}/.test(name)) return name
  return name.replace(/[A-Z][A-Z']*/g, (w, at: number) => {
    if (KEEP.has(w) || (w.length > 1 && !/[AEIOUY]/.test(w) && !['BLVD', 'DR', 'RD', 'ST', 'HWY', 'LN', 'CT', 'PL', 'MT', 'FT', 'JR', 'SR'].includes(w))) return w
    const small = w.toLowerCase()
    return at > 0 && SMALL.has(small) ? small : w.charAt(0) + small.slice(1)
  })
}

/** The crash record's own mark for a city street. */
const CITY_STREET = /^MU-/

export const itemName = (i: MyBlockItem): string => (i.name ? nameCase(i.kind === 'crash' ? i.name.replace(CITY_STREET, '') : i.name) : KIND_WORDS[i.kind][0])

/** The map's own words for a lot, as a driver would say them. */
const LOT_WORDS: Record<string, string> = { 'surface': 'open lot', 'multi-storey': 'parking deck', 'street side': 'on the street', 'lane': 'on the street', 'on kerb': 'on the street', 'half on kerb': 'on the street', 'underground': 'underground', 'rooftop': 'rooftop' }

const plainDetail = (i: MyBlockItem): string | null =>
  i.detail ? i.detail.replace(/_/g, ' ').split(' · ').map((x) => (i.kind === 'parking' ? LOT_WORDS[x] ?? x : x)).join(' · ') : null

export interface Row {
  id: string
  name: string
  detail: string | null
  organization: string | null
}

/** The list. The pieces of one path under one name are one row. */
export function rowsOf(items: readonly MyBlockItem[], group: Group): Row[] {
  const rows = new Map<string, Row & { pieces: number }>()
  for (const i of items) {
    const line = i.kind === 'bike_path' || i.kind === 'bike_lane'
    const key = line ? `${i.kind}|${i.name ?? ''}` : i.id
    const had = rows.get(key)
    if (had) had.pieces += 1
    else rows.set(key, { id: i.id, name: itemName(i), detail: itemDetail(i, group.kinds.length > 1), organization: i.organization_id ?? null, pieces: 1 })
  }
  return [...rows.values()].map(({ pieces, ...r }) => (pieces > 1 ? { ...r, detail: [r.detail, `${n(pieces)} stretches`].filter(Boolean).join(' · ') } : r))
}

/** "December 2024": a crash's day is only its month. */
export const monthOf = (day: string): string => new Date(`${day.slice(0, 7)}-15T12:00:00Z`).toLocaleDateString('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' })

/** `withKind`: said where a list mixes kinds. */
export function itemDetail(i: MyBlockItem, withKind = true): string | null {
  const kind = i.name && withKind ? KIND_WORDS[i.kind][0] : null
  const spaces = i.parking_spaces != null ? `${n(i.parking_spaces)} ${i.parking_spaces === 1 ? 'space' : 'spaces'}` : null
  const plain = plainDetail(i)
  // A lot's spaces come first: they are what a driver looks for. A kind of place is said once.
  const parts = [kind, spaces, plain && plain.toLowerCase() !== kind?.toLowerCase() ? plain : null, i.day && monthOf(i.day)].filter(Boolean)
  return parts.length ? cap(parts.join(' · ')) : null
}

export interface SinceChoice {
  label: string
  /** YYYY-MM-DD, or null for all we hold. */
  since: string | null
}

/** Times to choose from, counted back from the newest crash we hold and not from today: the source is years behind. */
export function sinceChoices(newest: string | undefined): SinceChoice[] {
  const year = Number(newest?.slice(0, 4))
  if (!Number.isInteger(year) || year < 1900) return []
  return [{ label: 'All years we have', since: null }, { label: `${year - 2} to ${year}`, since: `${year - 2}-01-01` }, { label: `${year} only`, since: `${year}-01-01` }]
}

type Point = [number, number]
export interface Placed {
  item: MyBlockItem
  lat: number
  lon: number
  /** A bike path's or lane's line, as [lat, lon] runs. */
  lines: Point[][]
}

/** A line's points as Leaflet takes them; none when it isn't a line. */
export function linePoints(geojson: string | null | undefined): Point[][] {
  if (!geojson) return []
  try {
    const shape = JSON.parse(geojson) as { type?: string; coordinates?: unknown }
    const runs = shape.type === 'LineString' ? [shape.coordinates] : shape.type === 'MultiLineString' ? shape.coordinates : []
    return (runs as [number, number][][]).map((run) => run.map(([lon, lat]) => [lat, lon] as Point)).filter((run) => run.length > 1)
  } catch {
    return []
  }
}

/** The items with a spot of their own. */
export const placed = (items: readonly MyBlockItem[]): Placed[] =>
  items.flatMap((item) => (item.latitude == null || item.longitude == null ? [] : { item, lat: item.latitude, lon: item.longitude, lines: linePoints(item.line_geojson) }))
