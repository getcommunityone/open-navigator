import { useQuery } from '@tanstack/react-query'
import { feature } from 'topojson-client'
import { geoBounds, geoCentroid, geoContains } from 'd3-geo'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'

/** The census map files the data explorer serves (same origin). */
const BASE = '/data/census-map'
const HOUR = 60 * 60_000

export interface Manifest {
  vintage: string
  metrics: { slug: string; label: string; table: string; format: string }[]
  county_topo_cdn: string
  state_topo_cdn: string
}

type Series = Record<string, number | null>
interface StateTrends {
  vintages: string[]
  by_state: Record<string, { NAME: string } & Record<string, Series | string>>
}
interface GeoTrends {
  vintages: string[]
  byGeoid: Record<string, { GEOID: string; NAME: string } & Record<string, Series | string>>
}

async function getJson<T>(url: string): Promise<T> {
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url}: ${r.status}`)
  return (await r.json()) as T
}

export const useManifest = () => useQuery({ queryKey: ['lab-claude', 'census', 'manifest'], queryFn: () => getJson<Manifest>(`${BASE}/manifest.json`), staleTime: HOUR, retry: 1 })
export const useStateTrends = () =>
  useQuery({ queryKey: ['lab-claude', 'census', 'state-trends'], queryFn: () => getJson<StateTrends>(`${BASE}/state_trends.json`), staleTime: HOUR, retry: 1 })
export const useCountyTrends = (fips: string | null) =>
  useQuery({
    queryKey: ['lab-claude', 'census', 'county-trends', fips],
    queryFn: () => getJson<GeoTrends>(`${BASE}/county_trends_${fips}.json`),
    enabled: Boolean(fips),
    staleTime: HOUR,
    retry: 1,
  })
export const usePlaceTrends = (fips: string | null) =>
  useQuery({
    queryKey: ['lab-claude', 'census', 'place-trends', fips],
    queryFn: () => getJson<GeoTrends>(`${BASE}/place_trends_${fips}.json`),
    enabled: Boolean(fips),
    staleTime: HOUR,
    retry: 1,
  })

export interface Shape {
  id: string
  name: string
  geometry: unknown
  type: 'Feature'
  properties: Record<string, unknown>
}

/** States and counties as GeoJSON features (lon/lat), from the manifest's outline files. */
export function useOutlines(manifest: Manifest | undefined) {
  const states = useQuery({
    queryKey: ['lab-claude', 'census', 'state-topo', manifest?.state_topo_cdn],
    queryFn: async () => {
      const topo = await getJson<{ objects: { states: unknown } }>(manifest!.state_topo_cdn)
      return (feature(topo, topo.objects.states).features as Shape[]).map((f) => ({ ...f, id: String(f.id).padStart(2, '0') }))
    },
    enabled: Boolean(manifest),
    staleTime: HOUR,
    retry: 1,
  })
  const counties = useQuery({
    queryKey: ['lab-claude', 'census', 'county-topo', manifest?.county_topo_cdn],
    queryFn: async () => {
      const topo = await getJson<{ objects: { counties: unknown } }>(manifest!.county_topo_cdn)
      return (feature(topo, topo.objects.counties).features as Shape[]).map((f) => ({ ...f, id: String(f.id).padStart(5, '0') }))
    },
    enabled: Boolean(manifest),
    staleTime: HOUR,
    retry: 1,
  })
  return { states, counties }
}

/** One state's city and town shapes, each tagged with the county its centre falls in. */
export function usePlaceShapes(manifest: Manifest | undefined, fips: string | null, counties: Shape[] | undefined) {
  return useQuery({
    queryKey: ['lab-claude', 'census', 'place-shapes', manifest?.vintage, fips, Boolean(counties)],
    enabled: Boolean(manifest && fips && counties),
    staleTime: HOUR,
    retry: 1,
    queryFn: async () => {
      const gj = await getJson<{ features: Shape[] }>(`${BASE}/${manifest!.vintage}/place_${fips}.geojson`)
      const mine = counties!.filter((c) => c.id.startsWith(fips!)).map((c) => ({ c, b: geoBounds(c) as [[number, number], [number, number]] }))
      return gj.features.map((f) => {
        const pt = geoCentroid(f) as [number, number]
        const hit = mine.find(({ c, b }) => pt[0] >= b[0][0] && pt[0] <= b[1][0] && pt[1] >= b[0][1] && pt[1] <= b[1][1] && geoContains(c, pt))
        return { geoid: String(f.properties.GEOID), name: String(f.properties.NAME), county: hit?.c.id ?? null, shape: f }
      })
    },
  })
}

export type Format = 'currency' | 'count' | 'percent' | 'ratio' | 'years' | 'minutes'
export interface LabMetric {
  slug: string
  group: string
  label: string
  format: Format
  /** Computed from two Census counts in the same file and year (numerator ÷ denominator × 100). */
  derived?: { num: string; den: string }
}

/** The measures the explorer offers, in plain words, grouped by theme. Only those the manifest serves are shown. */
const METRICS: LabMetric[] = [
  { slug: 'median_household_income', group: 'Income', label: 'Median household income', format: 'currency' },
  { slug: 'per_capita_income', group: 'Income', label: 'Income per person', format: 'currency' },
  { slug: 'gini_income_inequality', group: 'Income', label: 'Income inequality (Gini, 0 to 1)', format: 'ratio' },
  { slug: 'median_home_value', group: 'Housing', label: 'Median home value', format: 'currency' },
  { slug: 'median_gross_rent', group: 'Housing', label: 'Median monthly rent', format: 'currency' },
  { slug: 'median_gross_rent_pct_hhincome', group: 'Housing', label: 'Rent as a share of income', format: 'percent' },
  { slug: 'housing_units', group: 'Housing', label: 'Homes and apartments', format: 'count' },
  { slug: 'total_population', group: 'Population', label: 'Population', format: 'count' },
  { slug: 'median_age', group: 'Population', label: 'Median age', format: 'years' },
  { slug: 'poverty_rate', group: 'Poverty', label: 'Share of people below the poverty line', format: 'percent', derived: { num: 'population_income_below_poverty_level', den: 'poverty_universe' } },
  { slug: 'population_income_below_poverty_level', group: 'Poverty', label: 'People below the poverty line', format: 'count' },
  { slug: 'population_25_and_over_education_universe', group: 'Education', label: 'Adults 25 and older', format: 'count' },
  { slug: 'school_enrollment_total', group: 'Education', label: 'People enrolled in school', format: 'count' },
  { slug: 'unemployment_rate', group: 'Work', label: 'Unemployment rate', format: 'percent', derived: { num: 'unemployed_civilian', den: 'labor_force' } },
  { slug: 'travel_time_to_work_minutes', group: 'Work', label: 'Average commute to work', format: 'minutes' },
  { slug: 'labor_force', group: 'Work', label: 'People in the labor force', format: 'count' },
  { slug: 'health_insurance_civilian_noninstitutional_total', group: 'Health insurance', label: 'People counted for health insurance', format: 'count' },
]
export const GROUP_ORDER = ['Income', 'Housing', 'Population', 'Poverty', 'Education', 'Work', 'Health insurance']
export const DEFAULT_METRIC = 'median_household_income'

export function labMetrics(manifest: Manifest | undefined): LabMetric[] {
  const have = new Set(manifest?.metrics.map((m) => m.slug) ?? [])
  return METRICS.filter((m) => (m.derived ? have.has(m.derived.num) && have.has(m.derived.den) : have.has(m.slug)))
}

/** "table B19013" or "tables B17001" for a derived rate. */
export function metricTables(m: LabMetric, manifest: Manifest | undefined): string {
  const t = (slug: string) => manifest?.metrics.find((x) => x.slug === slug)?.table
  if (m.derived) {
    const a = t(m.derived.num)
    const b = t(m.derived.den)
    return a === b ? `table ${a}` : `tables ${a} and ${b}`
  }
  return `table ${t(m.slug) ?? ''}`.trim()
}

/** One region's values by year for a measure (derived measures computed per year where both counts exist). */
export function seriesOf(row: Record<string, Series | string> | undefined, m: LabMetric): Series {
  if (!row) return {}
  if (!m.derived) return (row[m.slug] as Series | undefined) ?? {}
  const num = (row[m.derived.num] as Series | undefined) ?? {}
  const den = (row[m.derived.den] as Series | undefined) ?? {}
  const out: Series = {}
  for (const y of Object.keys(num)) {
    const a = num[y]
    const b = den[y]
    if (a != null && b) out[y] = (100 * a) / b
  }
  return out
}

/** Every value is shown with one precision per format, so a list never mixes "$47.3K" and "$47,257". */
export function formatValue(v: number | null | undefined, f: Format): string {
  if (v == null || !Number.isFinite(v)) return '—'
  switch (f) {
    case 'currency':
      return `$${Math.round(v).toLocaleString('en-US')}`
    case 'count':
      return Math.round(v).toLocaleString('en-US')
    case 'percent':
      return `${v.toFixed(1)}%`
    case 'ratio':
      return v.toFixed(3)
    case 'years':
      return `${v.toFixed(1)} years`
    case 'minutes':
      return `${v.toFixed(1)} min`
  }
}

export function ordinal(n: number): string {
  const teen = n % 100 >= 11 && n % 100 <= 13
  const s = teen ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' } as Record<number, string>)[n % 10] ?? 'th'
  return `${n.toLocaleString('en-US')}${s}`
}

/** The 50 states and DC (territories have no peers on the national map). */
export const STATE_PEER_FIPS = Object.keys(STATE_FIPS_TO_CODE).filter((f) => Number(f) <= 56)

export interface Peer {
  id: string
  name: string
  value: number | null
}

/** Rank 1 = highest. Ties share a rank. Only peers with a value are counted. */
export function rankOf(peers: Peer[], id: string): { rank: number; of: number } | null {
  const me = peers.find((p) => p.id === id)
  if (me?.value == null) return null
  const valued = peers.filter((p) => p.value != null)
  return { rank: 1 + valued.filter((p) => (p.value as number) > (me.value as number)).length, of: valued.length }
}

export function median(values: number[]): number | null {
  if (!values.length) return null
  const s = [...values].sort((a, b) => a - b)
  const m = Math.floor(s.length / 2)
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2
}

/** The year shown for a series: the year asked when it has a value, else the closest year that does (later on a tie). */
export function closestYear(series: Series, asked: string): string | null {
  const years = Object.keys(series).filter((y) => series[y] != null)
  if (!years.length) return null
  if (series[asked] != null) return asked
  return years.sort((a, b) => Math.abs(+a - +asked) - Math.abs(+b - +asked) || +b - +a)[0]!
}

/** Years with a value, as a phrase: "2009–2012 and 2022". */
export function yearRuns(years: string[]): string {
  const ys = [...new Set(years)].map(Number).sort((a, b) => a - b)
  const runs: string[] = []
  for (let i = 0; i < ys.length; ) {
    let j = i
    while (j + 1 < ys.length && ys[j + 1] === ys[j]! + 1) j++
    runs.push(i === j ? `${ys[i]}` : `${ys[i]}–${ys[j]}`)
    i = j + 1
  }
  return runs.length > 1 ? `${runs.slice(0, -1).join(', ')} and ${runs[runs.length - 1]}` : (runs[0] ?? '')
}

/** "Tuscaloosa city, Alabama" → "Tuscaloosa"; "Tuscaloosa County, Alabama" → "Tuscaloosa County". */
export function shortName(name: string): string {
  return name.replace(/,\s*[^,]+$/, '').replace(/\s+(city|town|village|CDP|borough|municipality)$/i, '')
}

/** The kind of place a Census name is, for "a city", "a town", "a census place". */
export function placeKind(name: string): string {
  const m = /\s(city|town|village|CDP|borough|municipality)(,|$)/i.exec(name.replace(/,\s*[^,]+$/, ''))
  const k = m?.[1]?.toLowerCase()
  return k === 'cdp' ? 'census-designated place' : (k ?? 'place')
}

export const normPlace = (s: string) =>
  s
    .toLowerCase()
    .replace(/,\s*[^,]+$/, '')
    .replace(/\s+(city|town|village|cdp|borough|municipality)$/, '')
    .trim()

/** Sequential blues for Census values (green and red mean stance only; design system, stance colour rule). */
export const VALUE_RAMP = ['#e3eef9', '#b3d1ec', '#7aaed8', '#3f7fbf', '#1d4f91'] as const
export const NO_DATA = '#ecebe8'

export function quantileBreaks(values: number[], k = VALUE_RAMP.length): number[] {
  const s = [...values].sort((a, b) => a - b)
  if (!s.length) return []
  const out: number[] = []
  for (let i = 1; i < k; i++) out.push(s[Math.min(s.length - 1, Math.floor((i * s.length) / k))]!)
  return out
}
export function rampColor(v: number | null | undefined, breaks: number[]): string {
  if (v == null || !Number.isFinite(v)) return NO_DATA
  let i = 0
  while (i < breaks.length && v >= breaks[i]!) i++
  return VALUE_RAMP[Math.min(i, VALUE_RAMP.length - 1)]!
}
