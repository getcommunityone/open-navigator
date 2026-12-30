import { useQuery } from '@tanstack/react-query'
import type { LegendItem } from '../chart/ChartFrame'
import { fetchAlprCameraClusters, fetchAlprCameraStates } from '../../api/alprCameras'
import { fetchCrashClusters, fetchCrashStates, type CrashStates } from '../../api/deadlyCrashes'
import { fetchEntertainmentLocationStates, fetchEntertainmentLocations } from '../../api/entertainmentLocations'
import { CARE_KINDS, fetchHealthCenterClusters, fetchHealthCenterStates } from '../../api/healthCenters'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { mergeClose } from './clusterMapMath'
import { CAMERA_COLOR } from './cameraColor'
import { CRASH_COLOR } from './crashColor'
import { HEALTH_COLOR, HOSPITAL_COLOR } from './healthColor'
import { STATION_COLOR } from './stationColor'
import { fetchStationClusters, fetchStationStates, type StationKind } from '../../api/publicSafetyStations'
import { PARK_COLOR, PARK_INK, VENUE_COLOR, venueGroup } from './venueColor'
import { clusterRadius, spreadBubbles, type StateSiteBubble } from './siteMarkers'
import type { MapLayer } from './mapLayer'

/**
 * The locations layers with too many places to send one by one (#3978): venues and parks, deadly crashes, health centers
 * and cameras. The server groups them; the maps draw them as they draw data center sites: one counted circle per state on
 * the country's shapes, then marks and counted groups on a state's county shapes, and a street map only after a click
 * (owner, 2026-12-16: "use the same shape files and map process we are using for the other tabs").
 */
export type PointLayer = 'venues' | 'crashes' | 'health' | 'cameras' | StationKind

const LAYERS: readonly MapLayer[] = ['venues', 'crashes', 'health', 'cameras']
/** `stationKind` is the topic's kind of station (#4220): the one `stations` layer is fire and EMS on one topic, police on the other. */
export const pointLayerOf = (l: MapLayer, stationKind: StationKind | null = null): PointLayer | null => (l === 'stations' ? stationKind : LAYERS.includes(l) ? (l as PointLayer) : null)

/** One state's count, and the words its circle shows on hover. */
export interface PointState {
  code: string
  n: number
  title: string
}

/** A group the server sent (or one place, when `count` is 1), before it is placed on the map. */
export interface PointGroup {
  kind: string
  lat: number
  lon: number
  count: number
  /** One place's own name; null for a group. */
  name: string | null
}

export interface PointStates {
  available: boolean
  states: PointState[]
  /** The line over the map for a state (or the country, null) and what its ⓘ says; null when there is nothing to count. */
  line: (code: string | null) => { text: string; basis: string } | null
}

interface PointKind {
  color: string
  shape: 'round' | 'square'
  /** The number's colour; white when left out. */
  ink?: string
  one: string
  many: string
  /** How far apart two marks of this kind stay, in marks' units (about 7 px); wider for a kind that crowds out another. */
  near?: number
}

export interface PointCreditLine {
  label: string
  href: string
  text: string
  after?: string
}

/** West, south, east, north, in degrees. */
export type LonLatBox = readonly [number, number, number, number]

interface PointLayerSpec {
  /** What the layer shows, for "Loading …" and "… are not loaded yet". */
  things: string
  kinds: Record<string, PointKind>
  nationalKey: LegendItem
  stateKey: LegendItem[]
  /** One line per source, in legend order. */
  credit: PointCreditLine | readonly PointCreditLine[]
  states: () => Promise<PointStates>
  groups: (state: string, zoom: number, bbox?: LonLatBox) => Promise<{ available: boolean; groups: PointGroup[] }>
}

const fmt = (n: number) => n.toLocaleString('en-US')
const count = (n: number, one: string, many: string) => `${fmt(n)} ${n === 1 ? one : many}`
const nameOf = (code: string) => STATE_CODE_TO_NAME[code] ?? code
const inPlace = (code: string | null) => (code ? nameOf(code) : 'the United States')
const sum = (ns: readonly number[]) => ns.reduce((a, n) => a + n, 0)
/** The state is asked for by its code, so the box is the whole world: Alaska's far islands lie past the date line. */
const WORLD: LonLatBox = [-180, -85, 180, 85]

/** The line over the deadly crashes map and what its ⓘ says. Counts come from the served crashes; none to read, no line. */
export function crashLine(d: CrashStates, code: string | null): { text: string; basis: string } | null {
  if (!d.available || !d.first_year || !d.last_year) return null
  const at = code ? d.states.find((s) => s.state_code === code) : { crashes: d.crashes, deaths: d.deaths }
  if (!at || at.crashes < 1) return null
  const years = d.first_year === d.last_year ? `in ${d.last_year}` : `from ${d.first_year} to ${d.last_year}`
  return {
    text: `${count(at.deaths, 'person', 'people')} died in road crashes mapped in ${inPlace(code)} ${years}.`,
    basis:
      `${count(at.crashes, 'deadly crash', 'deadly crashes')} with a location, from the federal record of every crash on a public road where someone died within 30 days. ` +
      `Crashes with no usable location are left out, so the real total is a little higher. Crashes where no one died aren't in this record. We don't show who was in a crash.` +
      (d.provisional_year ? ` The ${d.provisional_year} numbers can still change.` : ''),
  }
}

const VENUE_WORDS = ['music venue, arena or stadium', 'music venues, arenas and stadiums'] as const
/** "143 music venues, arenas and stadiums and 2,962 parks"; a kind with none is left out. */
export function venueCounts(venues: number, parks: number): string {
  return [venues > 0 ? count(venues, ...VENUE_WORDS) : null, parks > 0 ? count(parks, 'park', 'parks') : null].filter(Boolean).join(' and ')
}

/** "217 health centers and 131 hospitals"; a kind with none is left out (#3128). */
export function careCounts(centers: number, hospitals: number): string {
  return [centers > 0 ? count(centers, 'health center', 'health centers') : null, hospitals > 0 ? count(hospitals, 'hospital', 'hospitals') : null].filter(Boolean).join(' and ')
}

const CARE_BASIS =
  'Federally funded health centers (community health centers) that the federal health agency HRSA lists, by site, and the hospitals in the federal HIFLD hospitals file. ' +
  'Other clinics, urgent care and treatment centers are not shown. A place without a mapped location is not counted.'

/** Fire and EMS and police stations, USGS National Structures Dataset (#4220). USGS keeps fire and EMS under one code. */
function stationSpec(kind: StationKind, w: { things: string; one: string; many: string; basis: string }): PointLayerSpec {
  return {
    things: w.things,
    kinds: { station: { color: STATION_COLOR, shape: 'round', one: w.one, many: w.many } },
    nationalKey: { key: `${kind}-state`, label: `Number: ${w.many} in the state`, color: STATION_COLOR, shape: 'dot', className: 'folio-dot-ring' },
    stateKey: [{ key: `${kind}-station`, label: `${w.one.charAt(0).toUpperCase()}${w.one.slice(1)}; a number is how many are close together`, color: STATION_COLOR, shape: 'dot', className: 'folio-dot-ring' }],
    credit: { label: 'Stations:', href: 'https://www.usgs.gov/programs/national-geospatial-program/national-map', text: 'U.S. Geological Survey, The National Map', after: ' (public domain)' },
    states: async () => {
      const d = await fetchStationStates(kind)
      return {
        available: d.available,
        states: d.states.map((s) => ({ code: s.state_code, n: s.stations, title: `${nameOf(s.state_code)}: ${count(s.stations, w.one, w.many)}` })),
        line: (code) => {
          const n = sum(d.states.filter((s) => !code || s.state_code === code).map((s) => s.stations))
          return n > 0 ? { text: `${count(n, w.one, w.many)} in ${inPlace(code)}.`, basis: w.basis } : null
        },
      }
    },
    groups: async (state, zoom, bbox = WORLD) => {
      const d = await fetchStationClusters({ kind, bbox, zoom, state })
      return {
        available: d.available,
        groups: [
          ...d.clusters.map((c) => ({ kind: 'station', lat: c.lat, lon: c.lon, count: c.count, name: null })),
          ...d.points.map((p) => ({ kind: 'station', lat: p.lat, lon: p.lon, count: 1, name: [p.name, p.city].filter(Boolean).join(', ') })),
        ],
      }
    },
  }
}

export const POINT_LAYERS: Record<PointLayer, PointLayerSpec> = {
  fire_ems: stationSpec('fire_ems', {
    things: 'Fire and EMS stations',
    one: 'fire or EMS station',
    many: 'fire and EMS stations',
    basis: 'The fire and emergency medical services stations that the U.S. Geological Survey (USGS) lists in its National Structures Dataset. USGS lists fire and EMS stations under one code, so they are not told apart here. A count is what USGS lists, not every station.',
  }),
  police: stationSpec('police', {
    things: 'Police stations',
    one: 'police station',
    many: 'police stations',
    basis: 'The police stations that the U.S. Geological Survey (USGS) lists in its National Structures Dataset. A count is what USGS lists, not every station.',
  }),
  venues: {
    things: 'Venues and parks',
    kinds: {
      park: { color: PARK_COLOR, shape: 'square', ink: PARK_INK, one: 'park', many: 'parks', near: 8.5 },
      venue: { color: VENUE_COLOR, shape: 'round', one: 'music venue, arena or stadium', many: 'music venues, arenas and stadiums' },
    },
    nationalKey: { key: 'venue-state', label: 'Number: parks, music venues, arenas and stadiums in the state (most are parks)', color: VENUE_COLOR, shape: 'dot', className: 'folio-dot-ring' },
    stateKey: [
      { key: 'venue', label: 'Music venue, arena or stadium; a number is how many are close together', color: VENUE_COLOR, shape: 'dot', className: 'folio-dot-ring' },
      { key: 'park', label: 'Park; a number is how many are close together', color: PARK_COLOR, shape: 'square' },
    ],
    credit: { label: 'Venues and parks:', href: 'https://www.openstreetmap.org/copyright', text: '© OpenStreetMap contributors', after: ' (ODbL)' },
    states: async () => {
      const d = await fetchEntertainmentLocationStates()
      const rows = d.states.map((s) => ({ code: s.state_code, n: s.total, venues: s.music_venues + s.arenas_or_stadiums, parks: s.parks }))
      return {
        available: d.available,
        states: rows.map((s) => ({ code: s.code, n: s.n, title: `${nameOf(s.code)}: ${venueCounts(s.venues, s.parks)}` })),
        line: (code) => {
          const at = code ? rows.filter((s) => s.code === code) : rows
          const words = venueCounts(sum(at.map((s) => s.venues)), sum(at.map((s) => s.parks)))
          return words ? { text: `${words} mapped in ${inPlace(code)}.`, basis: d.coverage_note } : null
        },
      }
    },
    groups: async (state, zoom, bbox = WORLD) => {
      const d = await fetchEntertainmentLocations({ bbox, zoom, state })
      return {
        available: d.available,
        groups: [
          ...d.clusters.map((c) => ({ kind: venueGroup(c.location_kind), lat: c.lat, lon: c.lon, count: c.count, name: null })),
          ...d.points.map((p) => ({ kind: venueGroup(p.location_kind), lat: p.lat, lon: p.lon, count: 1, name: [p.name, p.town].filter(Boolean).join(', ') })),
        ],
      }
    },
  },
  crashes: {
    things: 'Deadly crashes',
    kinds: { crash: { color: CRASH_COLOR, shape: 'round', one: 'deadly crash', many: 'deadly crashes' } },
    nationalKey: { key: 'crash-state', label: 'Number: crashes in the state where someone died', color: CRASH_COLOR, shape: 'dot', className: 'folio-dot-ring' },
    stateKey: [{ key: 'crash', label: 'Crash where someone died; a number is how many are close together', color: CRASH_COLOR, shape: 'dot', className: 'folio-dot-ring' }],
    credit: { label: 'Deadly crashes:', href: 'https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars', text: 'NHTSA, Fatality Analysis Reporting System' },
    states: async () => {
      const d = await fetchCrashStates()
      return {
        available: d.available,
        states: d.states.map((s) => ({ code: s.state_code, n: s.crashes, title: `${nameOf(s.state_code)}: ${count(s.deaths, 'person', 'people')} died in ${count(s.crashes, 'crash', 'crashes')}` })),
        line: (code) => crashLine(d, code),
      }
    },
    groups: async (state, zoom, bbox = WORLD) => {
      const d = await fetchCrashClusters({ bbox, zoom, state })
      return {
        available: d.available,
        groups: [
          ...d.clusters.map((c) => ({ kind: 'crash', lat: c.lat, lon: c.lon, count: c.count, name: null })),
          ...d.points.map((p) => ({ kind: 'crash', lat: p.lat, lon: p.lon, count: 1, name: null })),
        ],
      }
    },
  },
  // #3128: Care locations, health centers (round, grey) and hospitals (square, magenta). `?layer=health` stays the URL.
  health: {
    things: 'Care locations',
    kinds: {
      center: { color: HEALTH_COLOR, shape: 'round', one: 'health center', many: 'health centers' },
      hospital: { color: HOSPITAL_COLOR, shape: 'square', one: 'hospital', many: 'hospitals', near: 6.5 },
    },
    nationalKey: { key: 'health-state', label: 'Number: health centers and hospitals in the state', color: HEALTH_COLOR, shape: 'dot', className: 'folio-dot-ring' },
    stateKey: [
      { key: 'health-center', label: 'Health center; a number is how many are close together', color: HEALTH_COLOR, shape: 'dot', className: 'folio-dot-ring' },
      { key: 'hospital', label: 'Hospital; a number is how many are close together', color: HOSPITAL_COLOR, shape: 'square' },
    ],
    credit: [
      { label: 'Health center sites:', href: 'https://data.hrsa.gov/data/download', text: 'HRSA Data Warehouse', after: ', U.S. Health Resources and Services Administration' },
      { label: 'Hospitals:', href: 'https://www.arcgis.com/home/item.html?id=f36521f6e07f4a859e838f0ad7536898', text: 'HIFLD hospitals', after: ' (Homeland Infrastructure Foundation-Level Data)' },
    ],
    states: async () => {
      const d = await fetchHealthCenterStates()
      return {
        available: d.available,
        states: d.states.map((s) => ({ code: s.state_code, n: s.centers + (s.hospitals ?? 0), title: `${nameOf(s.state_code)}: ${careCounts(s.centers, s.hospitals ?? 0)}` })),
        line: (code) => {
          const at = d.states.filter((s) => !code || s.state_code === code)
          const words = careCounts(sum(at.map((s) => s.centers)), sum(at.map((s) => s.hospitals ?? 0)))
          return words ? { text: `${words} in ${inPlace(code)}.`, basis: CARE_BASIS } : null
        },
      }
    },
    groups: async (state, zoom, bbox = WORLD) => {
      const d = await fetchHealthCenterClusters({ bbox, zoom, state, kinds: CARE_KINDS })
      const kindOf = (k: string | undefined) => (k === 'hospital' ? 'hospital' : 'center')
      return {
        available: d.available,
        groups: [
          ...d.clusters.map((c) => ({ kind: kindOf(c.kind), lat: c.lat, lon: c.lon, count: c.count, name: null })),
          ...d.points.map((p) => ({ kind: kindOf(p.kind), lat: p.lat, lon: p.lon, count: 1, name: [p.name, p.city].filter(Boolean).join(', ') })),
        ],
      }
    },
  },
  cameras: {
    things: 'Camera locations',
    kinds: { camera: { color: CAMERA_COLOR, shape: 'round', one: 'license plate reader camera', many: 'license plate reader cameras' } },
    nationalKey: { key: 'camera-state', label: 'Number: license plate reader cameras mapped in the state', color: CAMERA_COLOR, shape: 'dot', className: 'folio-dot-ring' },
    stateKey: [{ key: 'camera', label: 'License plate reader camera; a number is how many are close together', color: CAMERA_COLOR, shape: 'dot', className: 'folio-dot-ring' }],
    credit: { label: 'Camera locations:', href: 'https://www.openstreetmap.org/copyright', text: '© OpenStreetMap contributors', after: ' and DeFlock (ODbL)' },
    states: async () => {
      const d = await fetchAlprCameraStates()
      return {
        available: d.available,
        states: d.states.map((s) => ({ code: s.state_code, n: s.cameras, title: `${nameOf(s.state_code)}: ${count(s.cameras, 'camera', 'cameras')} mapped` })),
        line: (code) => {
          const n = sum(d.states.filter((s) => !code || s.state_code === code).map((s) => s.cameras))
          return n > 0 ? { text: `${count(n, 'license plate reader camera', 'license plate reader cameras')} mapped in ${inPlace(code)}.`, basis: 'Flock Safety and other automated license plate readers, as mapped by DeFlock volunteers on OpenStreetMap. A count is what volunteers have mapped, so the real number is likely higher.' } : null
        },
      }
    },
    groups: async (state, zoom, bbox = WORLD) => {
      const d = await fetchAlprCameraClusters({ bbox, zoom, state })
      return { available: d.available, groups: d.clusters.map((c) => ({ kind: 'camera', lat: c.lat, lon: c.lon, count: c.count, name: null })) }
    },
  },
}

/** The per-state counts of a layer; asked for only while the layer is on. */
export function usePointStates(layer: PointLayer | null) {
  return useQuery({ queryKey: ['point-layer', layer, 'states'], queryFn: () => POINT_LAYERS[layer!].states(), enabled: layer != null, staleTime: 30 * 60_000, retry: 1 })
}

/**
 * A state's places, grouped by the server for a map drawn `unitPx` map units to the pixel. `bbox` asks for one part of the
 * state (#5638: a map zoomed in on its shapes), in finer groups; the state's last groups stay drawn until they arrive.
 */
export function usePointGroups(layer: PointLayer | null, state: string | null, unitPx: number, bbox: LonLatBox | null = null) {
  const zoom = groupZoom(unitPx, bbox ? CLOSE_ZOOM : undefined)
  const q = useQuery({
    queryKey: ['point-layer', layer, 'groups', state, zoom, ...(bbox ? [bbox.join(',')] : [])],
    queryFn: () => POINT_LAYERS[layer!].groups(state!, zoom, bbox ?? undefined),
    enabled: layer != null && state != null,
    staleTime: 10 * 60_000,
    retry: 1,
    placeholderData: (last, from) => (from?.queryKey[1] === layer && from.queryKey[3] === state ? last : undefined),
  })
  return { ...q, zoom }
}

/** The finest groups a zoomed-in part of a state asks for; from here in, the server sends most places one by one. */
const CLOSE_ZOOM = 14
/** The us-atlas Albers shapes draw about 16.8 units to a degree of longitude across the lower 48. */
const ALBERS_UNITS_PER_DEGREE = 16.8
/** One web-map zoom past the drawn map's scale, so the server's grid cells come out near 30 screen pixels and the marks, kept
 *  apart by `pointMarks`, follow where the places are rather than the grid. */
export function groupZoom(unitPx: number, closest = 12): number {
  const z = Math.log2(((ALBERS_UNITS_PER_DEGREE / unitPx) * 360) / 256)
  return Number.isFinite(z) ? Math.min(closest, Math.max(6, Math.round(z) + 1)) : 8
}

/** A group placed on the county shapes. */
export interface PointMark {
  key: string
  kind: string
  x: number
  y: number
  /** The mark's radius (half a square's side, a little more), in map units. */
  r: number
  lat: number
  lon: number
  count: number
  title: string
}

/** A mark's radius in map units: the data center marks' steps, and one more for a thousand or more. */
export const markRadius = (n: number, unit: number): number => (n === 1 ? unit * 0.9 : n < 1000 ? clusterRadius(n, unit) : unit * 2.9)

/**
 * The server's groups on the map. Each kind is merged on its own where two marks would crowd, so a count never mixes kinds;
 * then marks that would still cover each other are moved just apart, so every number can be read (a mark keeps its real
 * position for the street map). `unit` is about 7 screen pixels. A place the projection can't draw is left out.
 */
export function pointMarks(layer: PointLayer, groups: readonly PointGroup[], project: (lon: number, lat: number) => [number, number] | null, unit: number): PointMark[] {
  const { kinds } = POINT_LAYERS[layer]
  const marks = Object.keys(kinds).flatMap((kind) => {
    const k = kinds[kind]!
    const placed = groups.flatMap((g) => {
      const pt = g.kind === kind ? project(g.lon, g.lat) : null
      return pt ? [{ x: pt[0], y: pt[1], lat: g.lat, lon: g.lon, count: g.count, item: g.name }] : []
    })
    return mergeClose(placed, unit * (k.near ?? 5.2)).map((m) => ({
      key: `${kind}:${m.lat}:${m.lon}`,
      kind,
      x: m.x,
      y: m.y,
      r: markRadius(m.count, unit),
      lat: m.lat,
      lon: m.lon,
      count: m.count,
      title: m.count > 1 ? `${count(m.count, k.one, k.many)} close together` : m.item ? `${m.item} · ${k.one}` : k.one.charAt(0).toUpperCase() + k.one.slice(1),
    }))
  })
  return spreadBubbles(marks, unit * 0.2)
}

/** Only the key rows of the kinds drawn: no colour in the key that isn't on the map. */
export function pointStateKey(layer: PointLayer, marks: readonly PointMark[]): LegendItem[] {
  const spec = POINT_LAYERS[layer]
  const drawn = Object.entries(spec.kinds).filter(([k]) => marks.some((m) => m.kind === k)).map(([, v]) => v)
  return spec.stateKey.filter((i) => drawn.some((k) => k.color === i.color))
}

/** One circle per state, its area scaled by its count, as the data center sites draw (`stateSiteBubbles`). */
export function pointStateBubbles(states: readonly PointState[], centreOf: (code: string) => [number, number] | null, unit: number): StateSiteBubble[] {
  const max = Math.max(1, ...states.map((s) => s.n))
  return states
    .flatMap((s) => {
      const pt = s.n > 0 ? centreOf(s.code) : null
      return pt ? [{ code: s.code, n: s.n, title: s.title, counts: { operating: 0, under_construction: 0, planned: 0 }, x: pt[0], y: pt[1], r: unit * Math.max(1.4, 3.4 * Math.sqrt(s.n / max)) }] : []
    })
    .sort((a, b) => b.n - a.n || a.code.localeCompare(b.code))
}

/** Where a click on a mark opens the street map: on the place itself, or a few steps in on a group, which splits it. */
export interface StreetFocus {
  lat: number
  lon: number
  zoom: number
}
export function streetFocus(m: Pick<PointMark, 'lat' | 'lon' | 'count'>, zoom: number): StreetFocus {
  return { lat: m.lat, lon: m.lon, zoom: m.count === 1 ? 15 : Math.min(zoom + 2, 14) }
}
