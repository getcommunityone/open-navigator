// "Your place by the numbers" (#2034): the data explorer's metric picker and three-level drill-down
// (United States → state → county → its cities), rebuilt in the design system for the homepage concepts.
// Same files as /data-explorer/map/us/{year}/{metric}; see placeExplorerData.ts. The URL carries the whole
// state (?state=&city=&county=&metric=&year=), so every level can be shared, refreshed and backed out of.
import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { geoAlbersUsa, geoCentroid, geoContains, geoPath } from 'd3-geo'
import { feature as topoFeature } from 'topojson-client'
import { ChevronRight, ExternalLink, MapPin, TrendingDown, TrendingUp } from 'lucide-react'
import { formatMetricValueCompact, formatMetricValueDisplay } from '../../utils/censusMapTransforms'
import { groupMetricsForBrowser } from '../../utils/censusMetricGroups'
import { CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS } from '../../utils/censusDataDictionary'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { isDollarMetric } from '../../utils/inflation'
import { TILE_GRID } from './previewUtils'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import type { PreviewScope } from './previewData'
import {
  median,
  nearestYear,
  ordinal,
  rankOf,
  seriesOf,
  shortPlaceName,
  useCensusManifest,
  useCountyTopology,
  useCountyTrends,
  usePlaceShapes,
  usePlaceTrends,
  useStateTrends,
  valueOf,
  type TrendRow,
} from './placeExplorerData'

/** ["2009","2010","2011","2022"] → "2009–2011 and 2022". */
function yearRanges(ys: string[]): string {
  const out: string[] = []
  let start = ys[0]
  for (let i = 1; i <= ys.length; i++) {
    if (i < ys.length && Number(ys[i]) === Number(ys[i - 1]) + 1) continue
    out.push(start === ys[i - 1] ? start! : `${start}–${ys[i - 1]}`)
    start = ys[i]
  }
  return out.length > 1 ? `${out.slice(0, -1).join(', ')} and ${out[out.length - 1]}` : out[0] ?? ''
}

const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const STEPS = ['--c1-map-1', '--c1-map-2', '--c1-map-3', '--c1-map-4', '--c1-map-5']
/** A viewBox hugging the drawn shapes (plus a margin), so a wide or short area leaves no empty band in the card. */
const boxOf = (b: [[number, number], [number, number]], pad = 0) => {
  const m = 12 + pad * Math.max(b[1][0] - b[0][0], b[1][1] - b[0][1])
  return `${(b[0][0] - m).toFixed(1)} ${(b[0][1] - m).toFixed(1)} ${(b[1][0] - b[0][0] + 2 * m).toFixed(1)} ${(b[1][1] - b[0][1] + 2 * m).toFixed(1)}`
}
const W = 640
const H = 420

interface Area {
  id: string
  name: string
  value: number | null
  row: TrendRow | undefined
}

/** Five equal-count bins over the areas with a value. */
function makeScale(values: (number | null)[]) {
  const vals = values.filter((v): v is number => v != null).sort((a, b) => a - b)
  const cuts = vals.length ? [0.2, 0.4, 0.6, 0.8].map((q) => vals[Math.min(vals.length - 1, Math.floor(q * vals.length))]!) : []
  const step = (v: number | null) => (v == null ? -1 : cuts.filter((c) => v > c).length)
  return { step, fill: (v: number | null) => (step(v) < 0 ? 'var(--c1-map-0)' : `var(${STEPS[step(v)]})`), min: vals[0] ?? null, max: vals[vals.length - 1] ?? null }
}

function Sparkline({ points, parent, label, parentName, fmt }: { points: [string, number][]; parent: [string, number][]; label: string; parentName?: string; fmt: (v: number) => string }) {
  if (points.length < 2) return null
  const all = [...points, ...parent].map((p) => p[1])
  const lo = Math.min(...all)
  const hi = Math.max(...all)
  const years = [...new Set([...points, ...parent].map((p) => Number(p[0])))].sort()
  const x = (y: string) => ((Number(y) - years[0]!) / Math.max(1, years[years.length - 1]! - years[0]!)) * 280 + 10
  const y = (v: number) => 70 - ((v - lo) / Math.max(1e-9, hi - lo)) * 60
  // Solid only between consecutive survey years; a gap in the survey is drawn dashed, and every real year gets a dot.
  const d = (ps: [string, number][], gaps: boolean) =>
    ps.map((p, i) => {
      const jump = i > 0 && Number(p[0]) - Number(ps[i - 1]![0]) > 1
      return `${i === 0 || (jump && !gaps) ? 'M' : 'L'}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`
    }).join('')
  const gapPath = points
    .map((p, i) => (i > 0 && Number(p[0]) - Number(points[i - 1]![0]) > 1 ? `M${x(points[i - 1]![0]).toFixed(1)},${y(points[i - 1]![1]).toFixed(1)}L${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}` : ''))
    .join('')
  return (
    <div>
     <svg viewBox="0 0 300 96" width="100%" height="96" overflow="visible" role="img" aria-label={label} style={{ display: 'block' }}>
      {parent.length > 1 && <path d={d(parent, true)} fill="none" stroke="var(--c1-hairline-strong)" strokeWidth={2} strokeDasharray="4 4" />}
      <path d={d(points, false)} fill="none" stroke="var(--c1-primary)" strokeWidth={2.5} />
      {gapPath && <path d={gapPath} fill="none" stroke="var(--c1-primary)" strokeWidth={1.5} strokeDasharray="2 5" />}
      {(gapPath ? points : points.slice(-1)).map((p) => (
        <circle key={p[0]} cx={x(p[0])} cy={y(p[1])} r={gapPath ? 3 : 4} fill="var(--c1-primary)" />
      ))}
      <text x={10} y={92} fontSize={11} fill="var(--c1-muted)">{points[0]![0]}</text>
      <text x={290} y={92} fontSize={11} fill="var(--c1-muted)" textAnchor="end">{points[points.length - 1]![0]}</text>
      {(() => {
        // End labels sit beside their own dot, on the side away from the comparison line.
        const end = points[points.length - 1]!
        const pEnd = parent.length > 1 ? parent[parent.length - 1]! : null
        const below = pEnd ? y(pEnd[1]) < y(end[1]) : y(end[1]) < 20
        const first = points[0]!
        const pFirst = parent.length > 1 ? parent[0]! : null
        const firstBelow = y(first[1]) < 20 && !(pFirst && y(pFirst[1]) > y(first[1]))
        return (
          <>
            <text x={x(first[0]) + 6} y={y(first[1]) + (firstBelow ? 16 : -9)} fontSize={11} fontWeight={600} fill="var(--c1-primary-strong)">{fmt(first[1])}</text>
            <text x={x(end[0]) - 8} y={y(end[1]) + (below ? 16 : -9)} fontSize={11} fontWeight={600} fill="var(--c1-primary-strong)" textAnchor="end">{fmt(end[1])}</text>
          </>
        )
      })()}
    </svg>
    {(gapPath || (parent.length > 1 && parentName)) && <p className="c1-caption" style={{ margin: '2px 0 0', display: 'flex', gap: 14, flexWrap: 'wrap' }} aria-hidden="true">
      <span><span style={{ display: 'inline-block', width: 16, height: 3, background: 'var(--c1-primary)', verticalAlign: 'middle', marginRight: 6 }} />This place</span>
      {gapPath && <span><span style={{ display: 'inline-block', width: 16, borderTop: '2px dotted var(--c1-primary)', verticalAlign: 'middle', marginRight: 6 }} />Survey gap</span>}
      {parent.length > 1 && parentName && <span><span style={{ display: 'inline-block', width: 16, borderTop: '2px dashed var(--c1-hairline-strong)', verticalAlign: 'middle', marginRight: 6 }} />{parentName.replace(/ County$/, ' Co.')}</span>}
    </p>}
    </div>
  )
}

export default function PlaceExplorer({ scope }: { scope: PreviewScope }) {
  const [params, setParams] = useSearchParams()
  const manifest = useCensusManifest()
  const states = useStateTrends()
  const metrics = useMemo(() => (manifest.data?.metrics ?? []).filter((m) => !CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS.has(m.slug)), [manifest.data])
  const groups = useMemo(() => groupMetricsForBrowser(metrics), [metrics])
  const years = states.data?.vintages ?? []
  const metric = metrics.some((m) => m.slug === params.get('metric')) ? params.get('metric')! : 'median_household_income'
  const year = years.includes(params.get('year') ?? '') ? params.get('year')! : years[years.length - 1] ?? ''
  const label = metrics.find((m) => m.slug === metric)?.label ?? 'Median household income'
  // Dollar figures in the details panel are whole dollars ($47,263), never a mixed "$47.26K".
  const fmt = (v: number | null) =>
    v != null && metrics.find((m) => m.slug === metric)?.format === 'currency'
      ? new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(v)
      : formatMetricValueDisplay(metric, v, metrics)
  // Tiles, legend and the ranked list round to one precision ($99K, $1.2M, 5.1M); the details panel stays exact.
  const fmtC = (v: number | null) => {
    if (v == null) return '—'
    const f = metrics.find((m) => m.slug === metric)?.format
    if (f === 'currency' && Math.abs(v) >= 1000)
      return Math.abs(v) >= 1e6 ? `$${(v / 1e6).toFixed(1).replace(/\.0$/, '')}M` : `$${(v / 1000).toFixed(1)}K`
    if (f === 'count' || f === 'integer') return new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(v)
    return formatMetricValueCompact(metric, v, metrics, 'raw')
  }

  const fips = scope.state ? CODE_TO_FIPS[scope.state] ?? null : null
  const counties = useCountyTrends(fips)
  const places = usePlaceTrends(fips)
  const countyParam = params.get('county')
  const needShapes = Boolean(fips && (countyParam || scope.city))
  const topo = useCountyTopology(manifest.data?.county_topo_cdn, Boolean(fips))
  const placeGeo = usePlaceShapes(manifest.data?.vintage, fips, needShapes)
  const [hover, setHover] = useState<string | null>(null)
  const phone = useMediaQuery('(max-width: 639px)')

  const setParam = (next: Record<string, string | null>) =>
    setParams((prev) => {
      const p = new URLSearchParams(prev)
      for (const [k, v] of Object.entries(next)) v ? p.set(k, v) : p.delete(k)
      return p
    })

  // County shapes for the chosen state.
  const countyFeatures = useMemo(() => {
    if (!topo.data || !fips) return []
    const fc = topoFeature(topo.data, topo.data.objects.counties)
    return (fc.features as { id: string }[]).filter((f) => String(f.id).padStart(5, '0').startsWith(fips))
  }, [topo.data, fips])

  // The city picked by address search (?city=), matched by name among the state's places.
  const cityGeoid = useMemo(() => {
    if (!scope.city || !places.data) return null
    const want = scope.city.toLowerCase()
    const hit = Object.entries(places.data.byGeoid).find(([, r]) => shortPlaceName(r.NAME).toLowerCase() === want)
    return hit?.[0] ?? null
  }, [scope.city, places.data])

  const placeCentroids = useMemo(() => {
    const m = new Map<string, [number, number]>()
    for (const f of placeGeo.data?.features ?? []) m.set(f.properties.GEOID, geoCentroid(f))
    return m
  }, [placeGeo.data])

  // The county: from the URL, else the one the chosen city sits in.
  const countyGeoid = useMemo(() => {
    if (countyParam && countyParam.startsWith(fips ?? '-')) return countyParam
    if (!cityGeoid) return null
    const c = placeCentroids.get(cityGeoid)
    if (!c) return null
    const f = countyFeatures.find((cf) => geoContains(cf, c))
    return f ? String(f.id).padStart(5, '0') : null
  }, [countyParam, fips, cityGeoid, placeCentroids, countyFeatures])
  const countyFeature = countyFeatures.find((f) => String(f.id).padStart(5, '0') === countyGeoid)

  const level: 'nation' | 'state' | 'county' = countyGeoid ? 'county' : fips ? 'state' : 'nation'

  // The areas at the current level, with their values.
  const stateAreas: Area[] = useMemo(
    () =>
      Object.entries(states.data?.by_state ?? {})
        .filter(([f]) => STATE_FIPS_TO_CODE[f] && f !== '72')
        .map(([f, r]) => ({ id: STATE_FIPS_TO_CODE[f]!, name: r.NAME, value: valueOf(r, metric, year), row: r })),
    [states.data, metric, year],
  )
  const countyAreas: Area[] = useMemo(
    () => Object.entries(counties.data?.byGeoid ?? {}).map(([g, r]) => ({ id: g, name: r.NAME.replace(/,\s*[^,]+$/, ''), value: valueOf(r, metric, year), row: r })),
    [counties.data, metric, year],
  )
  const placeRowsInCounty = useMemo(() => {
    if (!countyFeature || !places.data) return [] as [string, TrendRow][]
    return Object.entries(places.data.byGeoid).filter(([g]) => {
      const c = placeCentroids.get(g)
      return c ? geoContains(countyFeature, c) : false
    })
  }, [countyFeature, places.data, placeCentroids])
  // City estimates cover fewer years: use the closest year that has them, and say so.
  const placeYearInfo = useMemo(() => nearestYear(placeRowsInCounty.map(([, r]) => r), metric, year), [placeRowsInCounty, metric, year])
  const placeYear = placeYearInfo.year ?? year
  const placeAreas: Area[] = useMemo(
    () => placeRowsInCounty.map(([g, r]) => ({ id: g, name: shortPlaceName(r.NAME), value: valueOf(r, metric, placeYear), row: r })),
    [placeRowsInCounty, metric, placeYear],
  )

  const peers = level === 'nation' ? stateAreas : level === 'state' ? countyAreas : placeAreas
  const levelYear = level === 'county' ? placeYear : year
  const scale = makeScale(peers.map((a) => a.value))
  const stateRow = fips ? states.data?.by_state[fips] : undefined
  const countyRow = countyGeoid ? counties.data?.byGeoid[countyGeoid] : undefined
  const placeRow = cityGeoid ? places.data?.byGeoid[cityGeoid] : undefined
  const nationValue = manifest.data?.national_ref?.[year]?.[metric]?.us ?? null
  const middleState = median(stateAreas.map((a) => a.value))

  // What the details panel describes: the most specific area chosen, at the year its level has data for.
  const countyName = countyRow?.NAME.replace(/,.*$/, '')
  const focus = placeRow
    ? { kind: 'city', name: shortPlaceName(placeRow.NAME), row: placeRow, year: placeYear, peers: placeAreas, peerWord: `places in ${countyName ?? 'the county'}`, parentName: countyName ?? scope.stateLabel, parentRow: countyRow ?? stateRow }
    : countyRow
      ? { kind: 'county', name: countyName!, row: countyRow, year, peers: countyAreas, peerWord: `${scope.stateLabel} counties`, parentName: scope.stateLabel, parentRow: stateRow }
      : stateRow
        ? { kind: 'state', name: scope.stateLabel ?? stateRow.NAME, row: stateRow, year, peers: stateAreas, peerWord: 'states, counting DC', parentName: 'United States', parentRow: undefined }
        : null
  const focusYear = focus?.year ?? year
  const focusValue = focus ? valueOf(focus.row, metric, focusYear) : nationValue
  const focusRank = focus ? rankOf(focusValue, focus.peers.map((p) => p.value)) : null
  const parentValue = focus?.parentRow ? valueOf(focus.parentRow, metric, focusYear) : focus ? nationValue : null
  // The trend chart runs from the first survey year to the year shown, and the change row covers the same span.
  const upTo = years.filter((y) => Number(y) <= Number(focusYear))
  const series = focus ? seriesOf(focus.row, metric, upTo) : []
  const parentSeries = focus?.parentRow ? seriesOf(focus.parentRow, metric, upTo) : []
  const base = series.length > 1 && series[0]![0] !== focusYear ? series[0]! : null
  const change = base && focusValue != null && base[1] ? ((focusValue - base[1]) / base[1]) * 100 : null
  const yearNote =
    (focus?.kind === 'city' || level === 'county') && placeYear !== year && placeYearInfo.available.length
      ? `City figures exist for ${yearRanges(placeYearInfo.available)}, so this shows ${placeYear}.`
      : null

  const pick = (a: Area) => {
    if (level === 'nation') setParam({ state: a.id, city: null, county: null })
    else if (level === 'state') setParam({ county: a.id, city: null })
    else setParam({ city: a.name })
  }

  // Map geometry for the state and county levels.
  const geo = useMemo(() => {
    if (level === 'state' && countyFeatures.length) {
      const proj = geoAlbersUsa().fitExtent([[8, 8], [W - 8, H - 8]], { type: 'FeatureCollection', features: countyFeatures })
      const path = geoPath(proj)
      return { path, shapes: countyFeatures.map((f) => ({ id: String(f.id).padStart(5, '0'), f })), box: boxOf(path.bounds({ type: 'FeatureCollection', features: countyFeatures })) }
    }
    if (level === 'county' && countyFeature) {
      const ids = new Set(placeAreas.map((p) => p.id))
      const shapes = (placeGeo.data?.features ?? []).filter((f) => ids.has(f.properties.GEOID)).map((f) => ({ id: f.properties.GEOID, f }))
      // Zoom to the towns rather than the whole county, so small places stay big enough to tap.
      // Zoom to the towns, with a margin of county around them, so towns read large without losing the county's context.
      const target = shapes.length ? { type: 'FeatureCollection', features: shapes.map((x) => x.f) } : countyFeature
      const proj = geoAlbersUsa().fitExtent([[24, 24], [W - 24, H - 24]], target)
      const path = geoPath(proj)
      return { path, shapes, outline: countyFeature, box: boxOf(path.bounds(target), 0.12) }
    }
    return null
  }, [level, countyFeatures, countyFeature, placeAreas, placeGeo.data])

  const ranked = [...peers].filter((a) => a.value != null).sort((a, b) => (b.value ?? 0) - (a.value ?? 0))
  const [showAll, setShowAll] = useState(false)
  // Phones show the top five with the chosen place pinned; wider screens show up to ten.
  const topN = phone ? 5 : 8
  const chosenId = cityGeoid ?? countyGeoid ?? scope.state
  const shown = showAll || ranked.length <= (phone ? 6 : 10)
    ? ranked
    : [...ranked.slice(0, topN), ...ranked.slice(topN).filter((a) => a.id === chosenId)]
  const byId = new Map(peers.map((a) => [a.id, a]))
  const levelWord = level === 'nation' ? 'state' : level === 'state' ? 'county' : 'city or town'
  const loadingMap = (level === 'state' && (topo.isPending || counties.isPending)) || (level === 'county' && (placeGeo.isPending || places.isPending))
  const failed = manifest.isError || states.isError

  if (failed)
    return (
      <div className="c1-empty">
        Census numbers aren't available right now. <Link to="/data-explorer">Try the data explorer</Link>.
      </div>
    )

  const crumb = (txt: string, onClick?: () => void) =>
    onClick ? (
      <button type="button" className="c1-crumb" onClick={onClick}>
        {txt}
      </button>
    ) : (
      <span className="c1-crumb is-here" aria-current="location">
        {txt}
      </span>
    )

  return (
    <div className="c1-px">
      <div className="c1-px-controls">
        <label className="c1-px-field">
          <span>Measure</span>
          <select value={metric} onChange={(e) => setParam({ metric: e.target.value })}>
            {groups.map((g) => (
              <optgroup key={g.id} label={g.title}>
                {g.metrics.map((m) => (
                  <option key={m.slug} value={m.slug}>
                    {m.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>
        <label className="c1-px-field c1-px-year">
          <span>Year</span>
          <select value={year} onChange={(e) => setParam({ year: e.target.value })}>
            {[...years].reverse().map((y) => (
              <option key={y} value={y}>
                {y === year && level === 'county' && placeYear !== year ? `${y} (cities: ${placeYear})` : y}
              </option>
            ))}
          </select>
        </label>
      </div>

      <nav className="c1-px-crumbs" aria-label="Drill-down level">
        {crumb(phone && countyRow ? 'US' : 'United States', level !== 'nation' || scope.city ? () => setParam({ state: null, city: null, county: null }) : undefined)}
        {fips && (
          <span className="c1-crumb-step">
            <ChevronRight size={14} aria-hidden="true" />
            {crumb(phone && placeRow ? scope.state ?? '' : scope.stateLabel ?? '', level !== 'state' || scope.city ? () => setParam({ county: null, city: null }) : undefined)}
          </span>
        )}
        {countyRow && (
          <span className="c1-crumb-step">
            <ChevronRight size={14} aria-hidden="true" />
            {crumb(phone ? countyRow.NAME.replace(/,.*$/, '').replace(/ County$/, ' Co.') : countyRow.NAME.replace(/,.*$/, ''), placeRow ? () => setParam({ city: null, county: countyGeoid }) : undefined)}
          </span>
        )}
        {placeRow && (
          <span className="c1-crumb-step">
            <ChevronRight size={14} aria-hidden="true" />
            {crumb(shortPlaceName(placeRow.NAME))}
          </span>
        )}
      </nav>

      <div className="c1-px-grid">
        <figure className="c1-px-stage" hidden={level === 'county' && phone}>
          <figcaption className="c1-px-stage-title">
            <strong>
              {label}, {level === 'nation' ? 'by state' : level === 'state' ? `by county in ${scope.stateLabel}` : `by city in ${countyRow?.NAME.replace(/,.*$/, '')}`}
            </strong>{' '}
            · {levelYear}
            <span className="c1-px-hint">
              {level === 'nation'
                ? phone
                  ? 'Choose a state below to see its counties.'
                  : 'Choose a state to see its counties.'
                : level === 'state'
                  ? 'Choose a county to see its cities and towns.'
                  : 'Choose a town for its details.'}
            </span>
          </figcaption>
          {level === 'nation' && phone ? (
            <label className="c1-px-field c1-px-statepick">
              <span>State</span>
              <select
                value=""
                onChange={(e) => {
                  const a = byId.get(e.target.value)
                  if (a) pick(a)
                }}
              >
                <option value="">Choose a state…</option>
                {[...stateAreas]
                  .sort((a, b) => a.name.localeCompare(b.name))
                  .map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name} ({fmtC(a.value)})
                    </option>
                  ))}
              </select>
            </label>
          ) : level === 'nation' ? (
            <div className="c1-tilemap" role="group" aria-label={`${label} by state, ${year}. Choose a state to see its counties.`}>
              {TILE_GRID.map(([code, r, c]) => {
                const a = byId.get(code)
                const s = scale.step(a?.value ?? null)
                return (
                  <button
                    key={code}
                    type="button"
                    className={`c1-tile${s >= 3 ? ' is-dark' : ''}`}
                    style={{ gridRow: r + 1, gridColumn: c + 1, background: scale.fill(a?.value ?? null) }}
                    onClick={() => a && pick(a)}
                  >
                    {code}
                    <small>{fmtC(a?.value ?? null)}</small>
                    <span className="c1-sr">{`, ${a?.name ?? code}, ${fmt(a?.value ?? null)}`}</span>
                  </button>
                )
              })}
            </div>
          ) : loadingMap ? (
            <div className="c1-skel" style={{ aspectRatio: `${W} / ${H}` }} />
          ) : geo ? (
            <svg viewBox={geo.box} className="c1-px-svg" aria-hidden="true">
              {'outline' in geo && geo.outline && <path d={geo.path(geo.outline) ?? ''} fill="var(--c1-sunken)" stroke="var(--c1-hairline)" strokeWidth={1} />}
              {[...geo.shapes].sort((a, b) => Number(a.id === countyGeoid || a.id === cityGeoid) - Number(b.id === countyGeoid || b.id === cityGeoid)).map(({ id, f }) => {
                const a = byId.get(id)
                const on = id === hover || id === countyGeoid || id === cityGeoid
                return (
                  <path
                    key={id}
                    d={geo.path(f) ?? ''}
                    fill={scale.fill(a?.value ?? null)}
                    stroke={on ? 'var(--c1-civic)' : '#ffffff'}
                    strokeWidth={on ? 1.8 : level === 'county' ? 0.3 : 0.6}
                    strokeLinejoin="round"
                    style={{ cursor: a ? 'pointer' : 'default' }}
                    onMouseEnter={() => setHover(id)}
                    onMouseLeave={() => setHover(null)}
                    onClick={() => a && pick(a)}
                  >
                    <title>{`${a?.name ?? id}: ${fmt(a?.value ?? null)}`}</title>
                  </path>
                )
              })}
            </svg>
          ) : (
            <p className="c1-empty">The map for this level couldn't load. The ranked list beside it has the same numbers.</p>
          )}
          <div className="c1-legend" aria-hidden="true" hidden={level === 'nation' && phone}>
            <span>{label}</span>
            <span className="c1-legend-swatches">
              <span style={{ background: 'var(--c1-map-0)' }} />
              {STEPS.map((v) => (
                <span key={v} style={{ background: `var(${v})` }} />
              ))}
            </span>
            <span>
              no data · {fmtC(scale.min)} → {fmtC(scale.max)}
            </span>
            {hover && byId.get(hover) && (
              <span style={{ color: 'var(--c1-ink)', fontWeight: 700 }}>
                {byId.get(hover)!.name}: {fmt(byId.get(hover)!.value)}
              </span>
            )}
          </div>
        </figure>

        <div className="c1-px-side">
          <section className="c1-px-detail" aria-live="polite" aria-label="Region details">
            <p className="c1-kicker">{focus ? focus.kind : 'nation'} · {focusYear}</p>
            <p className="c1-h2" style={{ fontSize: 24 }}>{focus?.name ?? (nationValue == null ? 'All states and DC' : 'United States')}</p>
            {!focus && nationValue == null ? (
              <div className="c1-stat">
                <span className="c1-stat-label">{label}, middle of all states (no national figure for {year})</span>
                <span className="c1-stat-figure">{fmt(middleState)}</span>
              </div>
            ) : (
              <div className="c1-stat">
                <span className="c1-stat-label">{label}</span>
                <span className="c1-stat-figure">{fmt(focusValue)}</span>
              </div>
            )}
            {focus && focusValue == null && <p className="c1-caption" style={{ margin: 0 }}>The survey has no {label.toLowerCase()} for {focus.name} in {focusYear}.</p>}
            {yearNote && <p className="c1-caption" style={{ margin: 0 }}>{yearNote}</p>}
            {!focus && scale.min != null && scale.max != null && (
              <p className="c1-caption" style={{ margin: 0 }}>
                States range from {fmtC(scale.min)} to {fmtC(scale.max)} in {year}.
              </p>
            )}
            <dl className="c1-px-facts">
              {focusRank && (
                <div>
                  <dt>Rank</dt>
                  <dd>
                    {ordinal(focusRank.rank)} of {focusRank.of} {focus?.peerWord}
                  </dd>
                </div>
              )}
              {focus && parentValue != null && (
                <div>
                  <dt>
                    {focus.parentName ?? 'Parent'} ({focusYear})
                  </dt>
                  <dd>{fmt(parentValue)}</dd>
                </div>
              )}
              {focus?.kind === 'state' && parentValue == null && middleState != null && (
                <div>
                  <dt>Middle of all states</dt>
                  <dd>{fmt(middleState)}</dd>
                </div>
              )}
              {change != null && base && (
                <div>
                  <dt>Since {base[0]}</dt>
                  <dd className={change >= 0 ? 'is-up' : 'is-down'}>
                    {change >= 0 ? <TrendingUp size={14} aria-hidden="true" /> : <TrendingDown size={14} aria-hidden="true" />}
                    {change >= 0 ? '+' : ''}
                    {change.toFixed(1)}%{isDollarMetric(metric) ? ' (not adjusted for inflation)' : ''}
                  </dd>
                </div>
              )}
            </dl>
            {focus && (
              <Sparkline
                points={series}
                parent={parentSeries}
                parentName={focus.parentName ?? undefined}
                fmt={(v) => fmtC(v)}
                label={`${label} for ${focus.name}, ${series[0]?.[0] ?? ''} to ${series[series.length - 1]?.[0] ?? ''}${parentSeries.length ? `, dashed line ${focus.parentName}` : ''}`}
              />
            )}
            {!focus && <p className="c1-caption" style={{ margin: 0 }}>{phone ? 'Choose a state above' : 'Choose a state on the map'}, or enter your address, to drill down.</p>}
            <div className="c1-px-links">
              {focus && scope.state && (
                <Link className="c1-btn c1-btn-primary c1-btn-sm" to={`/search${scope.query({ type: 'meetings' })}`}>
                  <MapPin size={14} aria-hidden="true" /> Meetings in {scope.city ?? scope.stateLabel}
                </Link>
              )}
              <Link className="c1-btn c1-btn-secondary c1-btn-sm" to={`/data-explorer/map/us/${year}/${metric}`}>
                Full data explorer <ExternalLink size={13} aria-hidden="true" />
              </Link>
            </div>
            <p className="c1-caption" style={{ margin: 0 }}>
              Source: U.S. Census Bureau, American Community Survey 5-year estimates, {focusYear}.
            </p>
          </section>

          <section className="c1-px-rank" aria-label={`Every ${levelWord}, ranked`}>
            <p className="c1-pills-label" style={{ margin: '0 0 6px' }}>
              {level === 'county' ? 'Cities and towns' : level === 'state' ? 'Counties' : 'States'}, highest first
            </p>
            {ranked.length === 0 && !loadingMap ? (
              <p className="c1-caption">No {levelWord} values for this measure and year.</p>
            ) : (
              <ol>
                {shown.map((a, i) => (
                  <li key={a.id} className={i > 0 && ranked.indexOf(a) !== ranked.indexOf(shown[i - 1]!) + 1 ? 'is-after-gap' : undefined}>
                    <button type="button" onClick={() => pick(a)} aria-current={a.id === countyGeoid || a.id === cityGeoid || a.id === scope.state ? 'true' : undefined}>
                      <span className="c1-px-bar" style={{ width: `calc((100% - 72px) * ${scale.max ? Math.max(0.04, (a.value ?? 0) / scale.max).toFixed(3) : 0})` }} aria-hidden="true" />
                      <span className="c1-px-name">
                        <span className="c1-px-num">{ranked.indexOf(a) + 1}.</span> {a.name}
                      </span>
                      <span className="c1-px-val">{fmtC(a.value)}</span>
                    </button>
                  </li>
                ))}
              </ol>
            )}
            {ranked.length > (phone ? 6 : 10) && (
              <button type="button" className="c1-btn c1-btn-quiet c1-btn-sm" onClick={() => setShowAll((v) => !v)} aria-expanded={showAll}>
                {showAll ? `Show top ${topN}` : `Show all ${ranked.length}`}
              </button>
            )}
          </section>
        </div>
      </div>
    </div>
  )
}
