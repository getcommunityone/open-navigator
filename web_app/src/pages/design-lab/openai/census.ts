// Census figures for the openai place explorer (#2115): the served /data/census-map files, read as they are.
import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { feature } from 'topojson-client'
import { geoCentroid, geoContains } from 'd3-geo'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'

export const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
/** The 50 states and DC: the peers a state is ranked among, and "the middle of all states". */
export const STATE_PEER_FIPS = Object.keys(STATE_FIPS_TO_CODE).filter((f) => f !== '72')

export type MetricFormat = 'currency' | 'count' | 'years' | 'ratio' | 'percent' | 'minutes'

export interface LabMetric {
  slug: string
  label: string
  group: string
  format: MetricFormat
  /** A share computed from two Census counts (numerator ÷ denominator), shown as a percent. */
  derived?: { num: string; den: string }
  /** The Census table the figure comes from (from the manifest; derived shares name both tables' metrics). */
  table?: string
  note?: string
}

/** The measures the explorer offers, in plain words, grouped by theme. Slugs are the manifest's. */
export const LAB_METRICS: LabMetric[] = [
  { slug: 'median_household_income', label: 'Median household income', group: 'Income', format: 'currency' },
  { slug: 'per_capita_income', label: 'Income per person', group: 'Income', format: 'currency' },
  { slug: 'gini_income_inequality', label: 'Income inequality (Gini index, 0 to 1)', group: 'Income', format: 'ratio', note: 'Higher means income is less evenly shared.' },
  { slug: 'median_home_value', label: 'Median home value', group: 'Housing', format: 'currency' },
  { slug: 'median_gross_rent', label: 'Median rent', group: 'Housing', format: 'currency' },
  { slug: 'median_gross_rent_pct_hhincome', label: 'Rent as a share of income', group: 'Housing', format: 'percent' },
  { slug: 'housing_units', label: 'Homes and apartments', group: 'Housing', format: 'count' },
  { slug: 'total_population', label: 'Population', group: 'Population', format: 'count' },
  { slug: 'median_age', label: 'Median age', group: 'Population', format: 'years' },
  {
    slug: 'poverty_rate',
    label: 'Share of people below the poverty line',
    group: 'Poverty',
    format: 'percent',
    derived: { num: 'population_income_below_poverty_level', den: 'poverty_universe' },
    note: 'People below the poverty line ÷ people whose poverty status was counted.',
  },
  { slug: 'population_income_below_poverty_level', label: 'People below the poverty line', group: 'Poverty', format: 'count' },
  { slug: 'school_enrollment_total', label: 'People enrolled in school', group: 'Education', format: 'count' },
  { slug: 'population_25_and_over_education_universe', label: 'Adults 25 and older', group: 'Education', format: 'count' },
  {
    slug: 'unemployment_rate',
    label: 'Unemployment rate',
    group: 'Work',
    format: 'percent',
    derived: { num: 'unemployed_civilian', den: 'labor_force' },
    note: 'Unemployed people ÷ the civilian labor force.',
  },
  { slug: 'travel_time_to_work_minutes', label: 'Average trip to work', group: 'Work', format: 'minutes' },
  { slug: 'labor_force', label: 'People in the labor force', group: 'Work', format: 'count' },
  {
    slug: 'health_insurance_civilian_noninstitutional_total',
    label: 'People in the health insurance count',
    group: 'Health insurance',
    format: 'count',
    note: 'The Census files served here hold this total only, not how many people are insured.',
  },
  {
    slug: 'health_insurance_under19_table_total',
    label: 'Children under 19 in the health insurance count',
    group: 'Health insurance',
    format: 'count',
    note: 'The Census files served here hold this total only, not how many children are insured.',
  },
]
export const METRIC_GROUPS = ['Income', 'Housing', 'Population', 'Poverty', 'Education', 'Work', 'Health insurance'] as const
export const DEFAULT_METRIC = 'median_household_income'
export const labMetric = (slug: string | null | undefined): LabMetric => LAB_METRICS.find((m) => m.slug === slug) ?? LAB_METRICS[0]!

export function fmtMetric(m: LabMetric, v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—'
  switch (m.format) {
    case 'currency':
      return `$${Math.round(v).toLocaleString('en-US')}`
    case 'count':
      return Math.round(v).toLocaleString('en-US')
    case 'years':
      return `${v.toFixed(1)} years`
    case 'minutes':
      return `${v.toFixed(1)} minutes`
    case 'ratio':
      return v.toFixed(3)
    case 'percent':
      return `${v.toFixed(1)}%`
  }
}

/** A difference in the metric's own unit: "$4,210", "1.2 points", "0.8 minutes". */
export function fmtDelta(m: LabMetric, d: number): string {
  const a = Math.abs(d)
  switch (m.format) {
    case 'currency':
      return `$${Math.round(a).toLocaleString('en-US')}`
    case 'count':
      return Math.round(a).toLocaleString('en-US')
    case 'years':
      return `${a.toFixed(1)} years`
    case 'minutes':
      return `${a.toFixed(1)} minutes`
    case 'ratio':
      return a.toFixed(3)
    case 'percent':
      return `${a.toFixed(1)} percentage points`
  }
}

type Series = Record<string, number>
export type CensusRow = { NAME?: string; GEOID?: string } & Record<string, Series | string | undefined>

export function valueOf(row: CensusRow | null | undefined, m: LabMetric, year: string): number | null {
  if (!row) return null
  if (m.derived) {
    const n = (row[m.derived.num] as Series | undefined)?.[year]
    const d = (row[m.derived.den] as Series | undefined)?.[year]
    return n != null && d ? (n / d) * 100 : null
  }
  const v = (row[m.slug] as Series | undefined)?.[year]
  return v != null && Number.isFinite(v) ? v : null
}

export function yearsWithValue(row: CensusRow | null | undefined, m: LabMetric, years: string[]): string[] {
  return years.filter((y) => valueOf(row, m, y) != null)
}

/** The available year closest to the one asked (the later one on a tie). */
export function closestYear(asked: string, available: string[]): string | null {
  if (!available.length) return null
  if (available.includes(asked)) return asked
  const a = Number(asked)
  return [...available].sort((x, y) => Math.abs(Number(x) - a) - Math.abs(Number(y) - a) || Number(y) - Number(x))[0]!
}

/** "2009–2012 and 2022" from a sorted list of years. */
export function yearRanges(years: string[]): string {
  const ns = years.map(Number).sort((a, b) => a - b)
  const parts: string[] = []
  for (let i = 0; i < ns.length; ) {
    let j = i
    while (j + 1 < ns.length && ns[j + 1] === ns[j]! + 1) j++
    parts.push(i === j ? String(ns[i]) : `${ns[i]}–${ns[j]}`)
    i = j + 1
  }
  return parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}` : (parts[0] ?? '')
}

export const median = (xs: number[]): number | null => {
  if (!xs.length) return null
  const s = [...xs].sort((a, b) => a - b)
  const mid = Math.floor(s.length / 2)
  return s.length % 2 ? s[mid]! : (s[mid - 1]! + s[mid]!) / 2
}

export interface Ranked {
  id: string
  name: string
  value: number
  rank: number
}

/** Peers with a value, highest first, with their true rank (ties share a rank). */
export function rankPeers(rows: { id: string; name: string; row: CensusRow | null | undefined }[], m: LabMetric, year: string): Ranked[] {
  const vals = rows.flatMap((r) => {
    const v = valueOf(r.row, m, year)
    return v == null ? [] : [{ id: r.id, name: r.name, value: v }]
  })
  vals.sort((a, b) => b.value - a.value || a.name.localeCompare(b.name))
  let rank = 0
  let prev: number | null = null
  return vals.map((v, i) => {
    if (v.value !== prev) rank = i + 1
    prev = v.value
    return { ...v, rank }
  })
}

export const placeShortName = (name: string | undefined) =>
  (name ?? '')
    .replace(/,.*$/, '')
    .replace(/\s+(city and borough|consolidated government \(balance\)|metropolitan government \(balance\)|unified government \(balance\)|city|town|village|borough|CDP|municipality|zona urbana|comunidad)$/i, '')
    .trim()
export const countyShortName = (name: string | undefined) => (name ?? '').replace(/,.*$/, '').trim()
const norm = (s: string | null | undefined) => (s ?? '').toLowerCase().replace(/[^a-z]/g, '')

// ── Loaders ─────────────────────────────────────────────────────────────────

interface Manifest {
  vintage: string
  county_topo_cdn: string
  state_topo_cdn: string
  metrics: { slug: string; label: string; format: string; table?: string }[]
  place_states: string[]
}
interface Trends {
  vintages: string[]
  by_state?: Record<string, CensusRow>
  byGeoid?: Record<string, CensusRow>
}

const hour = 60 * 60_000
async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`)
  return r.json() as Promise<T>
}

export const useManifest = () =>
  useQuery({ queryKey: ['lab-openai', 'census', 'manifest'], queryFn: () => getJson<Manifest>('/data/census-map/manifest.json'), staleTime: hour, retry: 1 })

export const useStateTrends = () =>
  useQuery({ queryKey: ['lab-openai', 'census', 'state-trends'], queryFn: () => getJson<Trends>('/data/census-map/state_trends.json'), staleTime: hour, retry: 1 })

export const useCountyTrends = (fips: string | null) =>
  useQuery({
    queryKey: ['lab-openai', 'census', 'county-trends', fips],
    queryFn: () => getJson<Trends>(`/data/census-map/county_trends_${fips}.json`),
    enabled: Boolean(fips),
    staleTime: hour,
    retry: 1,
  })

export const usePlaceTrends = (fips: string | null) =>
  useQuery({
    queryKey: ['lab-openai', 'census', 'place-trends', fips],
    queryFn: () => getJson<Trends>(`/data/census-map/place_trends_${fips}.json`),
    enabled: Boolean(fips),
    staleTime: hour,
    retry: 1,
  })

export interface GeoFeature {
  type: 'Feature'
  id: string
  properties: { name?: string; NAME?: string; GEOID?: string }
  geometry: GeoJSON.Geometry
}

/** State and county outlines (unprojected), from the manifest's `county_topo_cdn` (it holds both layers). */
export function useOutlines(url: string | undefined) {
  return useQuery({
    queryKey: ['lab-openai', 'census', 'outlines', url],
    queryFn: async () => {
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const topo = await getJson<any>(url!)
      const layer = (name: string, pad: number) =>
        (feature(topo, topo.objects[name]) as unknown as { features: GeoFeature[] }).features
          .filter((f) => f.geometry)
          .map((f) => ({ ...f, id: String(f.id).padStart(pad, '0') }))
      return { states: layer('states', 2), counties: layer('counties', 5) }
    },
    enabled: Boolean(url),
    staleTime: hour,
    retry: 1,
  })
}

/** City and town shapes of a state (the manifest's vintage). Served as octet-stream, so parsed from text. */
export function usePlaceShapes(fips: string | null, vintage: string | undefined) {
  return useQuery({
    queryKey: ['lab-openai', 'census', 'place-shapes', fips, vintage],
    queryFn: async () => {
      const r = await fetch(`/data/census-map/${vintage}/place_${fips}.geojson`)
      if (!r.ok) throw new Error(`place shapes HTTP ${r.status}`)
      const fc = JSON.parse(await r.text()) as { features: GeoFeature[] }
      return fc.features.filter((f) => f.geometry).map((f) => ({ ...f, id: String(f.properties.GEOID ?? f.id) }))
    },
    enabled: Boolean(fips && vintage),
    staleTime: hour,
    retry: 1,
  })
}

/** Which county each city or town is in: the county shape that holds the centre of the city's shape. */
export function usePlaceCounties(places: GeoFeature[] | undefined, counties: GeoFeature[] | undefined) {
  return useMemo(() => {
    const out = new Map<string, string>()
    if (!places || !counties) return out
    for (const p of places) {
      const c = geoCentroid(p as never)
      const hit = counties.find((k) => geoContains(k as never, c))
      if (hit) out.set(p.id, hit.id)
    }
    return out
  }, [places, counties])
}

/** The place row for a city name: an exact short-name match, incorporated places before census-designated ones. */
export function findPlace(rows: Record<string, CensusRow> | undefined, city: string | null): { id: string; row: CensusRow } | null {
  if (!rows || !city) return null
  const want = norm(city)
  const hits = Object.entries(rows).filter(([, r]) => norm(placeShortName(r.NAME)) === want)
  hits.sort(([, a], [, b]) => Number(/CDP/.test(a.NAME ?? '')) - Number(/CDP/.test(b.NAME ?? '')))
  const h = hits[0]
  return h ? { id: h[0], row: h[1] } : null
}

/** The middle of all states (counting DC) for a metric and year: there is no national median in these files. */
export function middleOfStates(st: Trends | undefined, m: LabMetric, year: string): number | null {
  if (!st?.by_state) return null
  return median(STATE_PEER_FIPS.flatMap((f) => {
    const v = valueOf(st.by_state![f], m, year)
    return v == null ? [] : [v]
  }))
}

/** The served metric's Census table ("B19013"), or the two tables of a derived share. */
export function tableOf(man: Manifest | undefined, m: LabMetric): string | null {
  const t = (slug: string) => man?.metrics.find((x) => x.slug === slug)?.table
  if (m.derived) {
    const a = t(m.derived.num)
    const b = t(m.derived.den)
    return a && b ? (a === b ? a : `${a} and ${b}`) : null
  }
  return t(m.slug) ?? null
}
