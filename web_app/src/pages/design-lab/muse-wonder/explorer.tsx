// Place explorer (#2116): the Census data explorer's best parts — grouped measure + year pickers, three levels,
// breadcrumbs, region detail (value, true rank, parent comparison, change, sparkline), and a ranked list that does
// the map's job for keyboard, screen-reader and phone users. Blue is the only Census hue; it never means a stance.
import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { feature } from 'topojson-client'
import { geoAlbersUsa, geoPath, geoContains, geoCentroid } from 'd3-geo'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import { groupMetricsForBrowser } from '../../../utils/censusMetricGroups'
import { nationalAggregate, readablePlace } from './data'
import { colorFromT, metricToDisplayT, quantileExtent } from '../../../utils/censusMapTransforms'
import { base } from './data'

const CODE_TO_FIPS: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
interface Metric { slug: string; label: string; format: string; table?: string }
interface Manifest { vintage: string; metrics: Metric[]; state_topo_cdn: string; county_topo_cdn: string }
type TopoJson = { objects: Record<string, unknown> }
type RowMap = Record<string, { GEOID?: string; NAME?: string; [k: string]: unknown }>
interface Trends { by_state?: RowMap; byGeoid?: RowMap; vintages?: string[] }

async function getJson<T>(url: string): Promise<T> { const r = await fetch(url); if (!r.ok) throw new Error(url); return (await r.json()) as T }
const ordinal = (n: number) => `${n}${n % 10 === 1 && n !== 11 ? 'st' : n % 10 === 2 && n !== 12 ? 'nd' : n % 10 === 3 && n !== 13 ? 'rd' : 'th'}`
function fmtVal(m: Metric | undefined, v: number | null | undefined): string {
  if (v == null || !Number.isFinite(v)) return '—'
  if (!m) return v.toLocaleString('en-US')
  if (m.format === 'currency') return v < 0 ? `-$${Math.round(Math.abs(v)).toLocaleString('en-US')}` : `$${Math.round(v).toLocaleString('en-US')}`
  if (m.format === 'percent') return `${v.toFixed(1)}%`
  if (m.format === 'ratio') return v.toFixed(3)
  if (m.format === 'years' || m.format === 'minutes') return v.toFixed(1)
  return Math.round(v).toLocaleString('en-US')
}
function seriesOf(row: Record<string, unknown> | undefined, slug: string): Array<{ y: string; v: number | null }> {
  const s = (row?.[slug] ?? {}) as Record<string, number>
  return Object.keys(s).sort().map((y) => ({ y, v: typeof s[y] === 'number' ? s[y]! : null }))
}
function Sparkline({ data, metric }: { data: Array<{ y: string; v: number | null }>; metric: Metric | undefined }) {
  const pts = data.filter((d) => d.v != null) as Array<{ y: string; v: number }>
  if (pts.length < 2) return <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>Not enough years on record for a trend line.</p>
  // #2116 round 12: one honest scale from zero, labelled, so a gap in the years never reads as a jump in value.
  const top = Math.max(...pts.map((d) => d.v))
  const step = 10 ** Math.floor(Math.log10(top || 1)); const niceMax = Math.ceil(top / step) * step
  const allYears = data.map((d) => d.y); const y0 = Number(allYears[0]); const y1 = Number(allYears[allYears.length - 1])
  // A true time axis: a ten-year gap is drawn ten years wide, as a dashed line, not one step.
  const x = (y: string) => 52 + ((Number(y) - y0) / Math.max(1, y1 - y0)) * 220
  const yv = (v: number) => 104 - (v / niceMax) * 92
  const segs: string[] = []; let cur: string[] = []
  const gaps: Array<[number, number, number, number]> = []
  let prev: { y: string; v: number } | null = null
  for (const d of pts) {
    if (prev && Number(d.y) - Number(prev.y) > 1) { if (cur.length > 1) segs.push(cur.join(' ')); gaps.push([x(prev.y), yv(prev.v), x(d.y), yv(d.v)]); cur = [] }
    cur.push(`${x(d.y)},${yv(d.v)}`); prev = d
  }
  if (cur.length > 1) segs.push(cur.join(' '))
  const gapLabel = gaps.length ? (() => { const i = pts.findIndex((d, k) => k > 0 && Number(d.y) - Number(pts[k - 1]!.y) > 1); return `${Number(pts[i - 1]!.y) + 1}–${Number(pts[i]!.y) - 1}` })() : null
  const ticks = [0, niceMax / 2, niceMax]
  return (
    <figure className="m-0">
      <svg viewBox="0 0 280 124" width="100%" height="124" role="img" aria-label={`Trend from ${pts[0]!.y} (${fmtVal(metric, pts[0]!.v)}) to ${pts[pts.length - 1]!.y} (${fmtVal(metric, pts[pts.length - 1]!.v)}), on a scale from zero`}>
        {ticks.map((t) => <g key={t}><line x1={50} x2={274} y1={yv(t)} y2={yv(t)} stroke="#e7e5e4" strokeWidth="1" /><text x={46} y={yv(t) + 4} fontSize="10" textAnchor="end" fill="#57534e">{fmtVal(metric, t)}</text></g>)}
        {segs.map((sg, i) => <polyline key={i} points={sg} fill="none" stroke="#2563eb" strokeWidth="2.5" strokeLinejoin="round" />)}
        {gaps.map(([ax, ay, bx, by], i) => <line key={`g${i}`} x1={ax} y1={ay} x2={bx} y2={by} stroke="#2563eb" strokeWidth="1.5" strokeDasharray="3 4" />)}
        {pts.map((d) => <circle key={d.y} cx={x(d.y)} cy={yv(d.v)} r="3.5" fill="#1d4ed8" />)}
        <text x={x(pts[0]!.y)} y={118} fontSize="10" fill="#57534e">{pts[0]!.y}</text>
        <text x={x(pts[pts.length - 1]!.y)} y={118} fontSize="10" textAnchor="end" fill="#57534e">{pts[pts.length - 1]!.y}</text>
      </svg>
      <figcaption className="text-xs" style={{ color: 'var(--mw-muted)' }}>{pts[0]!.y}: {fmtVal(metric, pts[0]!.v)} → {pts[pts.length - 1]!.y}: {fmtVal(metric, pts[pts.length - 1]!.v)}{gapLabel ? ` · dashed: no Census city figures ${gapLabel}` : ''}</figcaption>
    </figure>
  )
}

export default function PlaceExplorer({ state }: { state: string | null; city?: string | null }) {
  const [sp, setSp] = useSearchParams()
  const metricSlug = sp.get('metric') ?? 'median_household_income'
  const countyParam = sp.get('county')
  const placeParam = sp.get('city')
  const fips = state ? CODE_TO_FIPS[state] : undefined
  const manifestQ = useQuery({ queryKey: ['mw', 'census-manifest'], queryFn: () => getJson<Manifest>('/data/census-map/manifest.json'), staleTime: 60 * 60_000 })
  const metric = manifestQ.data?.metrics.find((m) => m.slug === metricSlug) ?? manifestQ.data?.metrics[0]
  const stateTrendsQ = useQuery({ queryKey: ['mw', 'state-trends'], queryFn: () => getJson<Trends>('/data/census-map/state_trends.json'), staleTime: 60 * 60_000 })
  const countyTrendsQ = useQuery({ queryKey: ['mw', 'county-trends', fips], queryFn: () => getJson<Trends>(`/data/census-map/county_trends_${fips}.json`), enabled: Boolean(fips), staleTime: 60 * 60_000 })
  const placeTrendsQ = useQuery({ queryKey: ['mw', 'place-trends', fips], queryFn: () => getJson<Trends>(`/data/census-map/place_trends_${fips}.json`), enabled: Boolean(fips), staleTime: 60 * 60_000 })
  const stateTopoQ = useQuery({ queryKey: ['mw', 'state-topo', manifestQ.data?.state_topo_cdn], queryFn: () => getJson<TopoJson>(manifestQ.data!.state_topo_cdn), enabled: Boolean(manifestQ.data), staleTime: 60 * 60_000 })
  const countyTopoQ = useQuery({ queryKey: ['mw', 'county-topo', manifestQ.data?.county_topo_cdn], queryFn: () => getJson<TopoJson>(manifestQ.data!.county_topo_cdn), enabled: Boolean(manifestQ.data && fips), staleTime: 60 * 60_000 })
  const placeGeoQ = useQuery({
    queryKey: ['mw', 'place-geo', fips, manifestQ.data?.vintage],
    queryFn: () => getJson<{ features: Array<{ properties: Record<string, string>; geometry: never }> }>(`/data/census-map/${manifestQ.data!.vintage}/place_${fips}.geojson`),
    enabled: Boolean(fips && manifestQ.data), staleTime: 60 * 60_000,
  })

  const level: 'nation' | 'state' | 'county' = !state ? 'nation' : countyParam ? 'county' : 'state'
  const yearsAvail = useMemo(() => {
    const src = level === 'county' ? placeTrendsQ.data?.byGeoid : level === 'state' ? countyTrendsQ.data?.byGeoid : stateTrendsQ.data?.by_state
    if (!src || !metric) return stateTrendsQ.data?.vintages ?? []
    const ys = new Set<string>()
    for (const r of Object.values(src)) { const s = r[metric.slug] as Record<string, number> | undefined; if (s) Object.keys(s).forEach((y) => ys.add(y)) }
    return [...ys].sort()
  }, [level, placeTrendsQ.data, countyTrendsQ.data, stateTrendsQ.data, metric])
  const requestedYear = sp.get('year') ?? yearsAvail[yearsAvail.length - 1] ?? '2024'
  // Places only have 2009–2012 and 2022: show the closest year and say so.
  const effYear = useMemo(() => {
    if (!yearsAvail.length) return requestedYear
    if (yearsAvail.includes(requestedYear)) return requestedYear
    const sorted = [...yearsAvail].sort((a, b) => Math.abs(+a - +requestedYear) - Math.abs(+b - +requestedYear))
    return sorted[0]!
  }, [yearsAvail, requestedYear])
  const yearAdjusted = effYear !== requestedYear

  const setParam = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(sp)
    for (const [k, v] of Object.entries(patch)) { if (v) next.set(k, v); else next.delete(k) }
    setSp(next, { preventScrollReset: true })
  }

  // County of the scoped/selected city, found by shape (place polygon inside a county polygon).
  const cityCounty = useMemo(() => {
    if (!placeParam || !placeGeoQ.data || !countyTopoQ.data || !fips) return null
    const place = placeGeoQ.data.features.find((f) => (f.properties.NAME ?? '').toLowerCase().startsWith(placeParam.toLowerCase()))
    if (!place) return null
    const counties = feature(countyTopoQ.data, countyTopoQ.data.objects.counties).features.filter((f: { id: string }) => String(f.id).startsWith(fips))
    const hit = counties.find((c: never) => { try { return geoContains(c, geoCentroid(place as never)) } catch { return false } })
    return hit ? { geoid: String((hit as { id: string }).id), name: (hit as { properties: { name: string } }).properties.name } : null
  }, [placeParam, placeGeoQ.data, countyTopoQ.data, fips])

  useEffect(() => {
    if (cityCounty && state && !countyParam && placeParam) setParam({ county: `${cityCounty.name} County` })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cityCounty?.geoid])

  const countyGeoid = useMemo(() => {
    if (!countyParam || !countyTrendsQ.data) return cityCounty?.geoid ?? null
    const rows = countyTrendsQ.data.byGeoid ?? {}
    const hit = Object.values(rows).find((r) => (r.NAME ?? '').toLowerCase() === countyParam.toLowerCase() || (r.NAME ?? '').toLowerCase().startsWith(countyParam.toLowerCase()))
    return (hit?.GEOID as string) ?? cityCounty?.geoid ?? null
  }, [countyParam, countyTrendsQ.data, cityCounty])

  interface Row { id: string; name: string; value: number | null; series: Array<{ y: string; v: number | null }>; raw: Record<string, unknown> }
  const rows: Row[] = useMemo(() => {
    if (!metric) return []
    const mk = (src: RowMap | undefined) => Object.entries(src ?? {}).map(([key, r]) => {
      const series = seriesOf(r, metric.slug)
      const atYear = series.find((s) => s.y === effYear)?.v ?? null
      return { id: (r.GEOID as string) ?? key, name: (r.NAME as string) ?? '', value: atYear, series, raw: r }
    }).sort((a, b) => (b.value ?? -Infinity) - (a.value ?? -Infinity))
    if (level === 'nation') return mk(stateTrendsQ.data?.by_state).filter((r) => r.value != null)
    if (level === 'state') return mk(countyTrendsQ.data?.byGeoid)
    const all = mk(placeTrendsQ.data?.byGeoid)
    if (!countyGeoid || !countyTopoQ.data || !placeGeoQ.data) return countyParam ? all.filter((r) => r.name.toLowerCase().includes((countyParam ?? '').replace(/ county$/i, '').toLowerCase())) : all
    // Filter to places whose shape lies in the county.
    const countyFeat = feature(countyTopoQ.data, countyTopoQ.data.objects.counties).features.find((f: { id: string }) => String(f.id) === countyGeoid)
    if (!countyFeat) return all
    const inCounty = new Set<string>()
    for (const f of placeGeoQ.data.features) {
      try {
        if (geoContains(countyFeat, geoCentroid(f as never))) inCounty.add(f.properties.GEOID ?? f.properties.NAME)
      } catch { /* shape edge: skip */ }
    }
    return all.filter((r) => inCounty.has(r.id) || inCounty.has(r.name))
  }, [metric, level, stateTrendsQ.data, countyTrendsQ.data, placeTrendsQ.data, effYear, countyGeoid, countyTopoQ.data, placeGeoQ.data, countyParam])

  const selected: Row | null = useMemo(() => {
    if (level === 'nation') return state ? rows.find((r) => STATE_FIPS_TO_CODE[r.id] === state) ?? null : null
    if (placeParam) return rows.find((r) => r.name.toLowerCase().startsWith(placeParam.toLowerCase())) ?? null
    if (level === 'state' && countyGeoid) return null
    return null
  }, [level, rows, state, placeParam, countyGeoid])
  const stateRow: Row | null = useMemo(() => {
    if (level !== 'state' || !fips || !metric) return null
    const r = stateTrendsQ.data?.by_state?.[fips]
    if (!r) return null
    const series = seriesOf(r, metric.slug)
    const nationRows = Object.entries(stateTrendsQ.data?.by_state ?? {}).map(([k, rr]) => ({ id: (rr.GEOID as string) ?? k, v: seriesOf(rr, metric.slug).find((s) => s.y === effYear)?.v ?? null })).sort((a, b) => (b.v ?? -Infinity) - (a.v ?? -Infinity))
    void nationRows
    return { id: fips, name: STATE_CODE_TO_NAME[state!] ?? state!, value: series.find((s) => s.y === effYear)?.v ?? null, series, raw: r }
  }, [level, fips, metric, stateTrendsQ.data, effYear, state])
  const detail: Row | null = selected ?? stateRow
  // #2116 (owner, 7 Dec 2026): the national view adds the states up where that is exact; medians stay "the middle state".
  const usFigure = useMemo(() => (level === 'nation' && metric ? nationalAggregate(stateTrendsQ.data?.by_state as never, metric.slug, metric.format, effYear) : null), [level, metric, stateTrendsQ.data, effYear])
  const parentValue = useMemo(() => {
    if (!metric) return null
    if (level === 'nation') {
      if (usFigure) return usFigure.value
      const vals = rows.map((r) => r.value).filter((v): v is number => v != null).sort((a, b) => a - b)
      return vals.length ? vals[Math.floor(vals.length / 2)]! : null
    }
    if (level === 'state' && fips) return seriesOf(stateTrendsQ.data?.by_state?.[fips], metric.slug).find((s) => s.y === effYear)?.v ?? null
    if (level === 'county' && countyGeoid) return seriesOf(countyTrendsQ.data?.byGeoid?.[countyGeoid], metric.slug).find((s) => s.y === effYear)?.v ?? null
    return null
  }, [level, metric, rows, fips, stateTrendsQ.data, countyTrendsQ.data, effYear, countyGeoid, usFigure])
  const parentName = level === 'nation' && usFigure ? `the United States (${usFigure.method === 'sum' ? '50 states and DC added up' : 'population-weighted across the 50 states and DC'})` : level === 'nation' ? `the middle state (median of ${rows.filter((r) => r.value != null).length} states and areas)` : level === 'state' ? (STATE_CODE_TO_NAME[state!] ?? state) : (countyParam ?? 'County')
  const levelName = level === 'nation' ? (rows.length === 52 ? 'states, DC and Puerto Rico' : 'states and areas') : level === 'state' ? `counties in ${STATE_CODE_TO_NAME[state!] ?? state}` : `cities and towns in ${countyParam ?? 'this county'}`

  const ext = useMemo(() => quantileExtent(rows.map((r) => r.value)), [rows])
  const countyMap = useMemo(() => {
    if (level !== 'county' || !countyTopoQ.data || !placeGeoQ.data || !countyGeoid) return null
    try {
      const counties = feature(countyTopoQ.data, countyTopoQ.data.objects.counties).features as unknown as Array<{ id: string; properties: { name: string } }>
      const countyFeat = counties.find((f) => String(f.id).padStart(5, '0') === countyGeoid)
      if (!countyFeat) return null
      const cproj = geoAlbersUsa().fitExtent([[16, 16], [664, 384]], countyFeat as never)
      const cpath = geoPath(cproj as never)
      const outline = cpath(countyFeat as never) ?? ''
      const byGeoid = new Map(placeGeoQ.data.features.map((f) => [f.properties.GEOID, f]))
      const points = rows.flatMap((r) => {
        const f = byGeoid.get(r.id)
        if (!f) return []
        const c = geoCentroid(f as never); const xy = cproj(c)
        if (!xy) return []
        return [{ id: r.id, name: r.name, value: r.value, x: xy[0], y: xy[1], fill: r.value == null ? '#e7e5e4' : colorFromT(metricToDisplayT(r.value, ext.min, ext.max, 'linear')) }]
      })
      return { outline, points }
    } catch { return null }
  }, [level, countyTopoQ.data, placeGeoQ.data, countyGeoid, rows, ext])

  const mapFeatures = useMemo(() => {
    try {
      if (level === 'nation' && stateTopoQ.data) {
        return feature(stateTopoQ.data, stateTopoQ.data.objects.states).features as Array<{ id: string; properties: { name: string }; geometry: never }>
      }
      if (level !== 'nation' && countyTopoQ.data && fips) {
        return (feature(countyTopoQ.data, countyTopoQ.data.objects.counties).features as Array<{ id: string; properties: { name: string }; geometry: never }>).filter((f) => String(f.id).startsWith(fips))
      }
    } catch { return [] }
    return []
  }, [level, stateTopoQ.data, countyTopoQ.data, fips])
  const proj = useMemo(() => geoAlbersUsa().fitExtent([[8, 8], [672, 392]], { type: 'FeatureCollection', features: mapFeatures } as never), [mapFeatures])
  const path = geoPath(proj as never)
  const rowById = useMemo(() => new Map(rows.map((r) => [r.id, r])), [rows])
  const isPhone = typeof window !== 'undefined' && window.matchMedia?.('(max-width: 640px)').matches
  const [showAll, setShowAll] = useState(false)
  const [showMap, setShowMap] = useState(false)
  const topN = isPhone ? 5 : 10
  const detailOutside = Boolean(detail && !rows.slice(0, topN).some((r) => r.id === detail.id) && rows.some((r) => r.id === detail.id))
  const listRows = showAll ? rows : [...rows.slice(0, topN), ...(detailOutside ? [detail!] : [])]

  if (manifestQ.isPending || stateTrendsQ.isPending) return <div className="mw-skel" style={{ minHeight: 360 }} aria-label="Loading place explorer" />
  if (manifestQ.isError || !metric) return <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>Census figures are unavailable right now. Meeting stories above still work.</p>
  const groups = groupMetricsForBrowser(manifestQ.data!.metrics)
  const statePeers: Array<{ id: string; value: number | null }> = !metric ? [] : Object.entries(stateTrendsQ.data?.by_state ?? {}).map(([k, rr]) => ({ id: (rr.GEOID as string) ?? k, value: seriesOf(rr, metric.slug).find((s) => s.y === effYear)?.v ?? null }))
  const isStateDetail = Boolean(detail && stateRow && detail.id === stateRow.id && !selected)
  const peers = isStateDetail ? statePeers : rows
  const peerLabel = isStateDetail ? 'states and areas' : levelName
  const detailRank = detail ? peers.filter((r) => r.value != null && detail.value != null && r.value > detail.value).length + 1 : null
  const detailSeries = detail?.series ?? []
  const firstPt = detailSeries.find((d) => d.v != null); const lastPt = [...detailSeries].reverse().find((d) => d.v != null)
  const change = firstPt && lastPt && firstPt.y !== lastPt.y ? lastPt.v! - firstPt.v! : null

  const pickRow = (r: Row) => {
    if (level === 'nation') setParam({ state: STATE_FIPS_TO_CODE[r.id] ?? null, county: null, city: null })
    else if (level === 'state') setParam({ county: r.name, city: null })
    else setParam({ city: r.name.replace(/ (city|town|CDP|borough|village)$/i, '') })
  }

  return (
    <div className="mw-card mw-census">
      {/* #2116 round 18: one card, one row of pickers (measure, year, place), map and ranking side by side. */}
      <div className="mw-census-controls">
        <label className="mw-census-field mw-census-measure">Measure
          <select className="border rounded-xl px-3 py-2 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 44 }} value={metric.slug} onChange={(e) => setParam({ metric: e.target.value })} aria-label="Measure, grouped by theme">
            {groups.map((g) => (
              <optgroup key={g.id} label={g.title}>{g.metrics.map((m) => <option key={m.slug} value={m.slug}>{m.label}</option>)}</optgroup>
            ))}
          </select>
        </label>
        <label className="mw-census-field">Year
          <select className="border rounded-xl px-3 py-2 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 44 }} value={requestedYear} onChange={(e) => setParam({ year: e.target.value })} aria-label="Year">
            {(stateTrendsQ.data?.vintages ?? yearsAvail).map((y) => <option key={y} value={y}>{y}</option>)}
          </select>
        </label>
        {level === 'nation' && (
          <label className="mw-census-field">State
            <select className="border rounded-xl px-3 py-2 bg-white" style={{ borderColor: 'var(--mw-line)', minHeight: 44 }} value={state ?? ''} onChange={(e) => setParam({ state: e.target.value || null, county: null, city: null })} aria-label="Go to a state (map alternative)">
              <option value="">All states</option>
              {[...rows].sort((a, b) => a.name.localeCompare(b.name)).map((r) => <option key={r.id} value={STATE_FIPS_TO_CODE[r.id] ?? ''}>{r.name}</option>)}
            </select>
          </label>
        )}
      </div>
      {!yearAdjusted && level === 'county' && <p className="mw-widened mb-3">The Census publishes city figures for 2009–2012 and 2022, so {effYear} is the latest year for towns.</p>}
      {yearAdjusted && <p className="text-sm rounded-xl px-3 py-2 mb-3" style={{ background: '#fffbeb', border: '1px solid #fde68a' }}>City figures exist for 2009–2012 and 2022, so this shows {effYear} (the closest year to {requestedYear}).</p>}
      {state && <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1 text-sm mb-4">
        <button type="button" className="mw-table-link" onClick={() => setParam({ state: null, county: null, city: null })}>United States</button>
        {state && <><span aria-hidden="true">›</span><button type="button" className="mw-table-link" onClick={() => setParam({ county: null, city: null })}>{STATE_CODE_TO_NAME[state] ?? state}</button></>}
        {state && countyParam && <><span aria-hidden="true">›</span><button type="button" className="mw-table-link" onClick={() => setParam({ city: null })}>{countyParam}</button></>}
        {state && countyParam && placeParam && <><span aria-hidden="true">›</span><span aria-current="page" className="font-semibold">{placeParam}</span></>}
      </nav>}

      <div className="mw-census-grid">
        <div className="flex flex-col gap-4 min-w-0">
        {isPhone && !showMap ? (
          <button type="button" className="mw-btn mw-btn-ghost self-start" onClick={() => setShowMap(true)}>Show the map</button>
        ) : (
        <div className="mw-census-map">
          {level === 'county' ? (
            <div className="p-2">
              <p className="font-semibold mb-1">{metric.label} — cities and towns in {countyParam}, {effYear}</p>
              {countyMap ? (
                <svg viewBox="0 0 680 400" width="100%" role="img" aria-label={`Map of places in ${countyParam} sized by ${metric.label}, ${effYear}`} style={{ display: 'block' }}>
                  <path d={countyMap.outline} fill="#f5f0e6" stroke="#a8a29e" strokeWidth="1.5" />
                  {countyMap.points.map((pt) => (
                    <g key={pt.id}>
                      <circle cx={pt.x} cy={pt.y} r="9" fill={pt.fill} stroke="#fff" strokeWidth="1.5"><title>{`${pt.name}: ${fmtVal(metric, pt.value)} (${effYear})`}</title></circle>
                    </g>
                  ))}
                  {selected && countyMap.points.filter((pt) => pt.id === selected.id).map((pt) => <g key="own"><circle cx={pt.x} cy={pt.y} r="12" fill="none" stroke="#0f766e" strokeWidth="3" />
                  <text x={pt.x > 520 ? pt.x - 16 : pt.x + 16} textAnchor={pt.x > 520 ? 'end' : 'start'} y={pt.y - 14} fontSize="18" fontWeight="700" fill="#0f766e" stroke="#fff" strokeWidth="4" paintOrder="stroke">{pt.name.replace(/ (city|town|CDP|borough|village)(,.*)?$/i, '').replace(/,.*$/, '')}</text></g>)}
                </svg>
              ) : <p className="text-sm" style={{ color: 'var(--mw-muted)' }}>Drawing the county map…</p>}
              <p className="text-sm m-0" style={{ color: 'var(--mw-muted)' }}>One circle per town. Darker = higher.</p>
              {rows.length === 0 && <p className="text-sm mt-2">No city figures on record in this county for {effYear}. Try another year or measure.</p>}
            </div>
          ) : mapFeatures.length ? (
            <svg viewBox="0 0 680 400" width="100%" role="img" aria-label={`Map of ${metric.label} by ${levelName}, ${effYear}`} style={{ display: 'block' }}>
              {mapFeatures.map((f) => {
                const r = rowById.get(String(f.id).padStart(level === 'nation' ? 2 : 5, '0')) ?? rowById.get(String(f.id))
                const fill = r?.value == null ? '#e7e5e4' : colorFromT(metricToDisplayT(r.value, ext.min, ext.max, 'linear'))
                return <path key={String(f.id)} className={r ? 'mw-map-path' : undefined} onClick={r ? () => pickRow(r) : undefined} d={path(f as never) ?? ''} fill={fill} stroke="#fff" strokeWidth="0.7"><title>{`${r?.name ?? f.properties.name}: ${fmtVal(metric, r?.value)} (${effYear})`}</title></path>
              })}
            </svg>
          ) : <div className="mw-skel" style={{ minHeight: 300 }} aria-label="Loading map shapes" />}
          <p className="text-xs px-2 pb-1 flex flex-wrap gap-x-4 gap-y-1" style={{ color: 'var(--mw-muted)' }}><span><span style={{ color: colorFromT(0) }}>■</span> lower value</span><span style={{ color: colorFromT(1), fontWeight: 700 }}>■ darker blue = higher value (not a side)</span><span><span style={{ color: '#e7e5e4' }}>■</span> no figure on record</span></p>
          <p className="text-xs px-2" style={{ color: 'var(--mw-muted)' }}>{level === 'nation' ? 'Tap a state, or pick one above.' : level === 'state' ? 'Tap or click a county, or a row in the list.' : 'Tap a town in the list to see its value.'}</p>
        </div>
        )}
            {detail && (
              <section className="mw-census-detail" aria-live="polite" aria-label="Region detail">
                <p className="mw-eyebrow">{level === 'nation' ? 'United States' : levelName}</p>
                <h3 className="mw-display text-2xl font-bold mt-1">{readablePlace(detail.name).name}{readablePlace(detail.name).kind && <span className="mw-type-tag ml-2 text-sm font-normal" style={{ color: 'var(--mw-muted)' }}>{readablePlace(detail.name).kind}</span>}</h3>
                <p className="mt-2"><span className="mw-display text-4xl font-bold">{fmtVal(metric, detail.value)}</span> <span style={{ color: 'var(--mw-muted)' }}>{metric.label}, {effYear}</span></p>
                <ul className="text-sm mt-2 flex flex-col gap-1" style={{ paddingLeft: 18 }}>
                  <li>Rank: <strong>{detail.value == null ? 'not ranked (no figure)' : `${ordinal(detailRank!)} of ${peers.filter((r) => r.value != null).length} ${peerLabel}`}</strong></li>
                  <li>Compared with {parentName}: <strong>{parentValue == null || detail.value == null ? '—' : `${fmtVal(metric, detail.value - parentValue)} ${detail.value >= parentValue ? 'above' : 'below'} (${fmtVal(metric, parentValue)})`}</strong></li>
                  <li>Change since {firstPt?.y ?? '—'}: <strong>{change == null ? '—' : `${change >= 0 ? '+' : ''}${fmtVal(metric, change)}`}</strong>{metric.format === 'currency' ? ' · not adjusted for inflation' : ''}</li>
                </ul>
                <div className="mt-3"><Sparkline data={detailSeries} metric={metric} /></div>
                <details className="mw-about mt-2"><summary>About this data</summary>
                  <p className="text-xs m-0" style={{ color: 'var(--mw-muted)' }}>U.S. Census Bureau, American Community Survey 5-year estimates, {effYear}{metric.table ? `, table ${metric.table}` : ''}. Shapes are Census {manifestQ.data!.vintage} boundaries. {usFigure ? 'The national figure adds up the 50 states and DC from these same tables.' : 'The national comparison is the middle state: a median can’t be added up from state medians.'}</p>
                </details>
                <p className="text-sm mt-2 flex flex-wrap gap-3">
                  <Link className="mw-table-link" to={`/data-explorer/map/us/2024/${metric.slug}`}>Full data explorer →</Link>
                  <Link className="mw-table-link" to={`${base('stories')}?${new URLSearchParams({ ...(state ? { state } : {}), ...(placeParam ? { city: placeParam } : {}) }).toString()}`}>Meetings in this place →</Link>
                </p>
              </section>
            )}
        </div>

        <div className="flex flex-col gap-4">
          <section className="mw-census-rank" aria-label={`Ranked list of ${levelName}`}>
            <h3 className="font-bold m-0 text-base">{metric.label} ranked — {levelName} ({effYear})</h3>
            {level === 'nation' && usFigure && <p className="text-sm mt-1 mb-0">United States: <strong className="mw-display text-lg">{fmtVal(metric, usFigure.value)}</strong> <span style={{ color: 'var(--mw-muted)' }}>({usFigure.method === 'sum' ? 'the 50 states and DC added up' : 'weighted by each state’s population'}; Puerto Rico not included). Tap a state or a row for its rank and trend.</span></p>}
            {level === 'nation' && !usFigure && parentValue != null && <p className="text-sm mt-1 mb-0">The middle of {rows.length} is <strong>{fmtVal(metric, parentValue)}</strong>. <span style={{ color: 'var(--mw-muted)' }}>A national median can&apos;t be added up from state medians, so we show the middle state instead.</span> Tap a state or a row for its rank and trend.</p>}
            <p className="text-xs mt-1" style={{ color: 'var(--mw-muted)' }}>{showAll ? `All ${rows.length}, highest first.` : `Top ${Math.min(topN, rows.length)}${detailOutside ? `, plus ${detail!.name}` : ''}.`}</p>
            <div className={showAll ? 'max-h-[420px] overflow-auto mt-2' : 'mt-2'}>
              {listRows.map((r, i) => (
                <div key={r.id}>{!showAll && i === topN && <div className="mw-rank-gap" aria-hidden="true">…</div>}<button type="button" className="mw-rank-row" aria-current={detail?.id === r.id} onClick={() => pickRow(r)}>
                  <span>{rows.indexOf(r) + 1}. {readablePlace(r.name).name}{readablePlace(r.name).kind && <span className="text-xs ml-1" style={{ color: 'var(--mw-muted)' }}>{readablePlace(r.name).kind}</span>}</span><strong>{fmtVal(metric, r.value)}</strong>
                </button></div>
              ))}
              {rows.length === 0 && <p className="text-sm">No figures on record for this level, measure and year.</p>}
            </div>
            {!showAll && rows.length > listRows.length && <button type="button" className="mw-table-link text-sm mt-2" onClick={() => setShowAll(true)}>Show all {rows.length}</button>}
            {showAll && rows.length > topN && <button type="button" className="mw-table-link text-sm mt-2 ml-3" onClick={() => setShowAll(false)}>Show fewer</button>}
          </section>
        </div>
      </div>
    </div>
  )
}
