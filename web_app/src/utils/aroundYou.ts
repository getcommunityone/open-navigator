// What our maps hold around a reader (#5864), from `POST /api/my-block` (#5848). The words and the picks, apart from the drawing,
// so they are tested without it. Every number is one the API sent; a kind it couldn't read is never shown as none.
import type { components } from '../lib/api.types'
import { fromHome, milesFrom, type Home } from './savedHome'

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
  /** Behind the ⓘ: what is counted, and what isn't. */
  how: string
}

const MAPPED = 'Mapped by volunteers on OpenStreetMap, so this is what is on the map, which is not everything there is.'
const PRIVATE = 'A shelter that keeps its address private is never counted or listed here.'
const g = (id: string, label: string, one: string, many: string, kinds: Kind[], color: string, how = MAPPED): Group => ({ id, label, one, many, kinds, color, how })

/** One thing on the map at a time, in this order. The first with anything on record is the one shown first. */
export const GROUPS: readonly Group[] = [
  g('cameras', 'License plate cameras', 'license plate camera', 'license plate cameras', ['camera'], '#6d28d9'),
  g('data-centers', 'Data centers', 'data center site', 'data center sites', ['data_center'], '#334155', 'Built, being built and planned sites on two public lists. A site known only by its town is counted for the town and has no spot on the map.'),
  g('parking', 'Parking areas', 'parking area', 'parking areas', ['parking'], '#1d4ed8', `${MAPPED} Most parking areas have no number of spaces there, and we never estimate one. Lots marked private are left out.`),
  g('parks', 'Parks and play', 'park or place to play', 'parks and places to play', ['park', 'playground', 'dog_park', 'nature_reserve', 'sports_field'], '#3f6212'),
  g('biking', 'Biking', 'bike path, lane or rack', 'bike paths, lanes and racks', ['bike_path', 'bike_lane', 'bike_parking'], '#0f766e', `${MAPPED} A lane on each side of a road is counted once.`),
  g('bus', 'Bus stops', 'bus stop', 'bus stops', ['bus_stop'], '#0369a1'),
  g('charging', 'Car charging', 'car charging place', 'car charging places', ['ev_charging'], '#4d7c0f'),
  g('food', 'Food help', 'place with food help', 'places with food help', ['food'], '#b45309', `Food pantries and meals on two public lists. A listing with no page of its own is left out, so the town’s page can have a few more. ${PRIVATE}`),
  g('shelter', 'Shelter', 'shelter or housing service', 'shelters and housing services', ['shelter'], '#9d174d', `From public lists of shelters and housing services. ${PRIVATE}`),
  g('health', 'Health care', 'hospital or health center', 'hospitals and health centers', ['health'], '#0e7490', 'Hospitals on the federal list, and health centers with federal funding, which see patients who can’t pay in full. The town’s page lists the health centers alone. Doctors’ offices are not counted.'),
  g('jobs', 'Job help', 'job center', 'job centers', ['jobs'], '#7c2d12', 'American Job Centers on the U.S. Department of Labor’s list.'),
  g('crashes', 'Deadly crashes', 'deadly crash', 'deadly crashes', ['crash'], '#44403c', 'Crashes with a death in the federal record, counted by where they happened.'),
  g('nonprofits', 'Nonprofits', 'nonprofit', 'nonprofits', ['nonprofit'], '#1e3a8a', '501(c)(3) organizations on the newest IRS list, by the ZIP code and town of their mailing address. Other tax-exempt groups are not counted.'),
]

const KIND_WORDS: Record<Kind, [string, string]> = {
  camera: ['License plate camera', 'license plate cameras'], data_center: ['Data center site', 'data center sites'],
  food: ['Food help', 'places with food help'], shelter: ['Shelter or housing service', 'shelters and housing services'],
  health: ['Hospital or health center', 'hospitals and health centers'], jobs: ['Job center', 'job centers'], crash: ['Deadly crash', 'deadly crashes'],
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
export function cardWords(group: Group, count: number, level: MyBlockLevel | undefined, years?: string | null): { number: string; label: string } {
  if (group.id === 'biking' && level?.bike_miles) return { number: level.bike_miles.toLocaleString('en-US'), label: 'Miles of bike paths and lanes' }
  const label = count === 1 && group.id !== 'jobs' && group.id !== 'health' ? cap(group.one) : group.label
  return { number: n(count), label: group.id === 'crashes' && years ? `${label}, ${years}` : label }
}

/** The headline of the kind picked: "47 parking areas in your neighborhood". `years`: the time a crash count is about. */
export function headline(group: Group, count: number, level: MyBlockLevel, where: string, years?: string | null): string {
  if (group.id === 'biking' && level.bike_miles) return `${level.bike_miles.toLocaleString('en-US')} ${level.bike_miles === 1 ? 'mile' : 'miles'} of bike paths and lanes ${where}`
  return `${count === 0 ? `No ${group.many} on record` : counted(count, group)} ${where}${group.id === 'crashes' && years ? `, ${years}` : ''}`
}

export const counted = (count: number, group: Group) => `${n(count)} ${count === 1 ? group.one : group.many}`

/** `mainZip`: the reader gave no ZIP code, so it is the one most people around them have, and may not be theirs. */
export const areaWords = (level: Level, town?: string | null, mainZip = false): string =>
  level === 'zip' && mainZip ? 'in the main ZIP code of your area' : ({ block_group: 'in your neighborhood', tract: 'in your wider neighborhood', zip: 'in your ZIP code', place: town ? `in ${town}` : 'in your town' })[level]

export const levelLabel = (level: Level, town?: string | null): string =>
  ({ block_group: 'Neighborhood', tract: 'Wider neighborhood', zip: 'ZIP code', place: town || 'Your town' })[level]

/**
 * The groups with something on record at a level, and in words the ones with none, the ones known only further out, the ones a
 * wider level knows by town alone (one of them could be here), and the unread.
 */
export function groupsAt(data: MyBlock, level: MyBlockLevel | undefined) {
  const unread = new Set<Kind>(data.unavailable ?? [])
  const wider = new Set<Kind>(data.wider_only ?? [])
  const levels = data.levels ?? []
  const further = levels.slice(levels.findIndex((l) => l.level === level?.level) + 1)
  const out = { here: [] as { group: Group; count: number }[], none: [] as Group[], maybe: [] as { group: Group; count: number }[], widerOnly: [] as Group[], unread: [] as Group[] }
  for (const group of GROUPS) {
    const count = groupCount(level, group)
    if (group.kinds.some((k) => unread.has(k))) out.unread.push(group)
    else if (count === null) {
      if (group.kinds.every((k) => wider.has(k))) out.widerOnly.push(group)
    } else if (count === 0) {
      const loose = Math.max(0, ...further.map((l) => group.kinds.reduce((a, k) => a + (l.known_by_town_only?.[k] ?? 0), 0)))
      if (loose > 0) out.maybe.push({ group, count: loose })
      else out.none.push(group)
    } else out.here.push({ group, count })
  }
  return out
}

export const maybeWords = ({ group, count }: { group: Group; count: number }): string =>
  `${counted(count, group)} ${count === 1 ? 'is' : 'are'} known only by ZIP code or town, so we can’t say whether ${count === 1 ? 'it is' : 'any is'} in this area.`

export const noneWords = (groups: readonly Group[], where: string): string | null =>
  groups.length ? `None on record ${where}: ${listed(groups.map((x) => lower(x.label)))}.` : null

/** The line under the title: spaces for parking, miles for biking, and what a mixed group is made of. */
export function groupDetail(group: Group, level: MyBlockLevel): string | null {
  if (group.id === 'parking') {
    const areas = level.parking_areas_with_spaces ?? 0
    if (level.parking_spaces == null || areas === 0) return 'The map has no number of spaces for any of them.'
    const permit = level.parking_spaces_by_permit ?? 0
    const customers = level.parking_spaces_for_customers ?? 0
    const who = [permit > 0 && `${n(permit)} are by permit`, customers > 0 && `${n(customers)} are for customers`].filter((x): x is string => Boolean(x))
    return `${n(level.parking_spaces)} spaces in the ${n(areas)} ${areas === 1 ? 'area' : 'areas'} where the map has the number.${who.length ? ` Of those, ${listed(who)}.` : ''}`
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

/** What isn't on the map or in the list, and why; null when all of it is. `items` is what the list was sent, `total` what there is. */
export function mapNote(group: Group, level: MyBlockLevel, total: number, items: readonly MyBlockItem[]): string | null {
  const onMap = group.id !== 'nonprofits'
  const notes: string[] = []
  if (!onMap) notes.push('Nonprofits are listed by the ZIP code or town of their mailing address, so they are not on the map.')
  if (items.length < total) notes.push(`${onMap ? 'The list and the map have' : 'The list has'} the first ${n(items.length)} of ${n(total)}.`)
  const loose = onMap ? group.kinds.reduce((a, k) => a + (level.known_by_town_only?.[k] ?? 0), 0) : 0
  if (loose > 0) notes.push(`${n(loose)} ${loose === 1 ? 'is' : 'are'} known only by ZIP code or town, so ${loose === 1 ? 'it has' : 'they have'} no spot on the map.`)
  return notes.join(' ') || null
}

const SMALL = new Set(['of', 'the', 'and', 'for', 'in', 'at', 'to', 'on', 'a', 'an', 'by'])
/** Initials and compass points that stay in capitals. Initials with no vowel do without being named here. */
const KEEP = new Set([
  'USA', 'US', 'UA', 'VA', 'NE', 'SE', 'AL', 'YMCA', 'YWCA', 'NAACP', 'PTA', 'PTO', 'AMVETS', 'NAMI', 'ABC', 'AIDS', 'HIV', 'ALS', 'AME', 'UCC', 'UMC', 'GIS', 'II', 'III', 'IV', 'VI',
  'AIA', 'ARC', 'AAUW', 'DAR', 'IEEE', 'ASCE', 'BPOE', 'UNA', 'UAB', 'USO', 'ROTC', 'STEM', 'STEAM', 'LGBTQ', 'IA', 'CA', 'PA', 'OK', 'MA', 'GA', 'IL', 'OH',
])
const SHORT = new Set(['BLVD', 'DR', 'RD', 'ST', 'HWY', 'LN', 'CT', 'PL', 'MT', 'FT', 'JR', 'SR', 'PKWY', 'MR', 'MRS', 'CH'])

/** A name the source keeps in capitals, as it is usually written. One in mixed case is left alone. */
export function nameCase(name: string): string {
  if (/[a-z]/.test(name) || !/[A-Z]{4}/.test(name)) return name
  return name.replace(/[A-Z][A-Z'’]*/g, (w, at: number) => {
    // A road's number: SR-6, I-359.
    if (/^-\d/.test(name.slice(at + w.length)) || KEEP.has(w) || (w.length > 1 && !/[AEIOUY]/.test(w) && !SHORT.has(w))) return w
    const small = w.toLowerCase()
    if (at > 0 && SMALL.has(small) && !/,\s*$/.test(name.slice(0, at))) return small
    return /^MC[A-Z]{3}/.test(w) ? `Mc${w.charAt(2)}${small.slice(3)}` : w.charAt(0) + small.slice(1)
  })
}

/** The crash record's own mark for a city street. */
const CITY_STREET = /^MU-/

/** A camera's name in the source is its maker's. */
const maker = (i: MyBlockItem) => (i.kind === 'camera' && i.name ? `Made by ${i.name}` : null)

export const itemName = (i: MyBlockItem): string => (i.name && i.kind !== 'camera' ? nameCase(i.kind === 'crash' ? i.name.replace(CITY_STREET, '') : i.name) : KIND_WORDS[i.kind][0])

/** The map's own words for a lot, as a driver would say them. */
const LOT_WORDS: Record<string, string> = { 'surface': 'open lot', 'multi-storey': 'parking deck', 'street side': 'on the street', 'lane': 'on the street', 'on kerb': 'on the street', 'half on kerb': 'on the street', 'underground': 'underground', 'rooftop': 'rooftop' }

const plainDetail = (i: MyBlockItem): string | null =>
  i.kind === 'camera' ? null : i.detail ? nameCase(i.detail).replace(/_/g, ' ').split(' · ').map((x) => (i.kind === 'parking' ? LOT_WORDS[x] ?? x : x)).join(' · ') : null

export interface Row {
  id: string
  name: string
  detail: string | null
  organization: string | null
  link: { href: string; words: string } | null
}

const SITES: readonly Kind[] = ['food', 'shelter', 'health', 'jobs']

/** Where a place's record can be read. A crash's is the whole country's file, and a camera's or a lot's row stands for many. */
export function itemLink(i: MyBlockItem): Row['link'] {
  if (!i.source_url || !/^https?:\/\//.test(i.source_url) || i.kind === 'crash') return null
  return { href: i.source_url, words: SITES.includes(i.kind) ? 'Website' : 'See the source' }
}

/** The list. The pieces of one path under one name are one row, and so are the cameras of one maker. */
export function rowsOf(items: readonly MyBlockItem[], group: Group, all = true, home: Home | null = null): Row[] {
  if (group.id === 'cameras') {
    const makers = new Map<string, number>()
    for (const i of items) makers.set(i.name ?? '', (makers.get(i.name ?? '') ?? 0) + 1)
    return [...makers].sort((a, b) => Number(!a[0]) - Number(!b[0]) || b[1] - a[1])
      .map(([name, count]) => ({ id: name || 'none', name: name ? `Made by ${name}` : 'Maker not on the map', detail: all ? `${n(count)} ${count === 1 ? 'camera' : 'cameras'}` : null, organization: null, link: null }))
  }
  const rows = new Map<string, Row & { pieces: number }>()
  // From a home, the nearest first; what has no spot of its own comes last.
  const miles = new Map(home ? placed(items).map((p) => [p.item, milesFrom(home, p)]) : [])
  const ordered = home ? [...items].sort((a, b) => (miles.get(a) ?? Infinity) - (miles.get(b) ?? Infinity) || 0) : items
  const away = (i: MyBlockItem) => (miles.has(i) ? fromHome(miles.get(i)!) : null)
  for (const i of ordered) {
    const line = i.kind === 'bike_path' || i.kind === 'bike_lane'
    const key = line ? `${i.kind}|${i.name ?? ''}` : i.id
    const had = rows.get(key)
    if (had) had.pieces += 1
    else rows.set(key, { id: i.id, name: itemName(i), detail: [itemDetail(i, group.kinds.length > 1), away(i)].filter(Boolean).join(' · ') || null, organization: i.organization_id ?? null, link: line || i.kind === 'parking' || i.organization_id ? null : itemLink(i), pieces: 1 })
  }
  return [...rows.values()].map(({ pieces, ...r }) => (pieces > 1 ? { ...r, detail: [r.detail, `${n(pieces)} stretches`].filter(Boolean).join(' · ') } : r))
}

/** Every source of what is listed, each once: some must be credited wherever their records show. */
export const credits = (items: readonly MyBlockItem[]): string | null => [...new Set(items.flatMap((i) => i.attribution ?? []))].join(' · ') || null

/** `withKind`: said where a list mixes kinds. */
export function itemDetail(i: MyBlockItem, withKind = true): string | null {
  const kind = i.name && withKind && i.kind !== 'camera' ? KIND_WORDS[i.kind][0] : null
  const spaces = i.parking_spaces != null ? `${n(i.parking_spaces)} ${i.parking_spaces === 1 ? 'space' : 'spaces'}` : null
  const plain = plainDetail(i)
  // A lot's spaces come first: they are what a driver looks for. A kind of place is said once.
  const parts = [kind, maker(i), spaces, plain && plain.toLowerCase() !== kind?.toLowerCase() ? plain : null, i.day && monthOf(i.day)].filter(Boolean)
  return parts.length ? cap(parts.join(' · ')) : null
}

export interface SinceChoice {
  label: string
  /** YYYY-MM-DD, or null for all we hold. */
  since: string | null
}

/** "December 2024": a crash's day is only its month. */
export const monthOf = (day: string): string => new Date(`${day.slice(0, 7)}-15T12:00:00Z`).toLocaleDateString('en-US', { month: 'long', year: 'numeric', timeZone: 'UTC' })

const year = (day: string | undefined): number | null => {
  const y = Number(day?.slice(0, 4))
  return Number.isInteger(y) && y >= 1900 ? y : null
}

const span = (from: number, to: number) => (from >= to ? String(to) : `${from} to ${to}`)

/** Times to choose from, counted back from the newest crash we hold and not from today: the source is years behind. */
export function sinceChoices(oldest: string | undefined, newest: string | undefined): SinceChoice[] {
  const [from, to] = [year(oldest), year(newest)]
  if (from === null || to === null) return []
  const back = [to - 2, to].filter((y) => y > from).map((y) => ({ label: span(y, to), since: `${y}-01-01` }))
  return [{ label: span(from, to), since: null }, ...back]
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

/** "The nearest one on the map is 0.4 miles from your home." Null unless every one on record was sent: a nearer one could be missing. */
export function nearestWords(items: readonly MyBlockItem[], total: number, home: Home | null): string | null {
  const spots = placed(items)
  if (!home || spots.length === 0 || items.length < total) return null
  const miles = fromHome(Math.min(...spots.map((p) => milesFrom(home, p))))
  return spots.length === 1 ? `It is ${miles}, in a straight line.` : `The nearest one on the map is ${miles}, in a straight line.`
}
