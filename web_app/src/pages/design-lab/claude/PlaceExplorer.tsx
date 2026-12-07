// "Facts about my place": the data explorer's best parts (one grouped measure picker, a year, three levels with
// breadcrumbs, a ranked list beside the map, and a region card with rank, parent, change and a sparkline).
import { useEffect, useId, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { geoAlbersUsa, geoContains, geoPath } from 'd3-geo'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import { useMediaQuery } from '../../../hooks/useMediaQuery'
import {
  DEFAULT_METRIC,
  GROUP_ORDER,
  NO_DATA,
  STATE_PEER_FIPS,
  VALUE_RAMP,
  closestYear,
  formatValue,
  labMetrics,
  median,
  metricTables,
  normPlace,
  ordinal,
  placeKind,
  quantileBreaks,
  rampColor,
  rankOf,
  seriesOf,
  shortName,
  useCountyTrends,
  useManifest,
  useOutlines,
  usePlaceShapes,
  usePlaceTrends,
  useStateTrends,
  yearRuns,
  type LabMetric,
  type Peer,
  type Shape,
} from './census'
import { AddressSearch, LAB } from './ui'
import { scopeQuery, type LabScope } from './scope'
import type { GeocodeHit } from './data'

const FIPS_OF: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const W = 640
const H = 420

interface Props {
  scope: LabScope
  sp: URLSearchParams
  setParam: (key: string, value: string | null, replace?: boolean) => void
  onPlace: (state: string | null, city: string | null, extra?: Record<string, string | null>) => void
}

type Series = Record<string, number | null>

/** A sparkline over the years that have a value; a missing year breaks the line rather than bridging it. */
function Sparkline({ series, years, format, label }: { series: Series; years: string[]; format: LabMetric['format']; label: string }) {
  const have = years.filter((y) => series[y] != null)
  if (have.length < 2) return null
  const first = have[0]!
  const last = have[have.length - 1]!
  const span = years.slice(years.indexOf(first), years.indexOf(last) + 1)
  const vals = have.map((y) => series[y] as number)
  const lo = Math.min(...vals)
  const hi = Math.max(...vals)
  const w = 220
  const h = 48
  const x = (i: number) => (span.length === 1 ? w / 2 : (i / (span.length - 1)) * (w - 8) + 4)
  const y = (v: number) => (hi === lo ? h / 2 : h - 6 - ((v - lo) / (hi - lo)) * (h - 12))
  const runs: string[][] = []
  let cur: string[] = []
  span.forEach((yr, i) => {
    const v = series[yr]
    if (v == null) {
      if (cur.length) runs.push(cur)
      cur = []
    } else cur.push(`${x(i).toFixed(1)},${y(v).toFixed(1)}`)
  })
  if (cur.length) runs.push(cur)
  const missing = span.filter((yr) => series[yr] == null)
  const gapNote = missing.length ? `No figure for ${yearRuns(missing)}, so the line breaks there.` : null
  return (
    <figure className="c1-spark">
      <svg viewBox={`0 0 ${w} ${h}`} width={w} height={h} role="img" aria-label={`${label}, ${first} to ${last}: from ${formatValue(series[first], format)} to ${formatValue(series[last], format)}.${gapNote ? ` ${gapNote}` : ''}`}>
        {runs.map((r, i) =>
          r.length === 1 ? <circle key={i} cx={r[0]!.split(',')[0]} cy={r[0]!.split(',')[1]} r={2.5} fill={VALUE_RAMP[4]} /> : <polyline key={i} points={r.join(' ')} fill="none" stroke={VALUE_RAMP[4]} strokeWidth={2} />,
        )}
      </svg>
      <figcaption>
        <span>
          {first} · {formatValue(series[first], format)}
        </span>
        <span>
          {last} · {formatValue(series[last], format)}
        </span>
      </figcaption>
      {gapNote ? <p className="c1-spark-gap">{gapNote}</p> : null}
    </figure>
  )
}

interface Region {
  id: string
  name: string
  kindWord: string
  series: Series
  year: string | null
  value: number | null
  rank: { rank: number; of: number } | null
  peerWord: string
  parent: { name: string; value: number | null; year: string | null } | null
}

function RegionCard({ r, metric, askedYear, years, tables, yearNote, links }: { r: Region; metric: LabMetric; askedYear: string; years: string[]; tables: string; yearNote: string | null; links: React.ReactNode }) {
  const f = metric.format
  const firstYear = years.find((y) => r.series[y] != null) ?? null
  const first = firstYear ? r.series[firstYear] : null
  let change: string | null = null
  if (first != null && r.value != null && firstYear && r.year && firstYear !== r.year) {
    if (f === 'percent') {
      const d = r.value - first
      change = `${d >= 0 ? 'Up' : 'Down'} ${Math.abs(d).toFixed(1)} points since ${firstYear}`
    } else if (first !== 0) {
      const pct = ((r.value - first) / Math.abs(first)) * 100
      change = `${pct >= 0 ? 'Up' : 'Down'} ${Math.abs(pct).toFixed(0)}% since ${firstYear}${f === 'currency' ? ' (not adjusted for inflation)' : ''}`
    }
  }
  let vsParent: string | null = null
  if (r.parent?.value != null && r.value != null && r.parent.value !== 0) {
    if (f === 'percent') {
      const d = r.value - r.parent.value
      vsParent = `${Math.abs(d).toFixed(1)} points ${d >= 0 ? 'above' : 'below'} ${r.parent.name} (${formatValue(r.parent.value, f)})`
    } else {
      const pct = ((r.value - r.parent.value) / Math.abs(r.parent.value)) * 100
      vsParent = Math.abs(pct) < 0.5 ? `About the same as ${r.parent.name} (${formatValue(r.parent.value, f)})` : `${Math.abs(pct).toFixed(0)}% ${pct >= 0 ? 'above' : 'below'} ${r.parent.name} (${formatValue(r.parent.value, f)})`
    }
  }
  return (
    <section className="c1-region" aria-labelledby="region-h" aria-live="polite">
      <p className="c1-eyebrow">{r.kindWord}</p>
      <h3 id="region-h" className="c1-region-name">
        {r.name}
      </h3>
      <p className="c1-region-metric">
        {metric.label}
        {r.year ? `, ${r.year}` : ''}
      </p>
      <p className="c1-region-value">{formatValue(r.value, f)}</p>
      {yearNote && r.year !== askedYear ? <p className="c1-fig-scope is-wider">{yearNote}</p> : null}
      <dl className="c1-facts">
        {r.rank ? (
          <div>
            <dt>Rank</dt>
            <dd>
              {ordinal(r.rank.rank)} highest of {r.rank.of.toLocaleString('en-US')} {r.peerWord}
            </dd>
          </div>
        ) : null}
        {vsParent ? (
          <div>
            <dt>Compared with</dt>
            <dd>{vsParent}</dd>
          </div>
        ) : null}
        {change ? (
          <div>
            <dt>Change</dt>
            <dd>{change}</dd>
          </div>
        ) : null}
      </dl>
      <Sparkline series={r.series} years={years} format={f} label={`${metric.label} in ${r.name}`} />
      <p className="c1-source">
        Source: U.S. Census Bureau, American Community Survey 5-year estimates, {tables}
        {metric.derived ? ' (rate computed from the two counts)' : ''}.
      </p>
      <div className="c1-region-links">{links}</div>
    </section>
  )
}

function RankedList({ peers, selected, onPick, metric, title, compact }: { peers: Peer[]; selected: string | null; onPick: (id: string) => void; metric: LabMetric; title: string; compact: boolean }) {
  const [all, setAll] = useState(false)
  const sorted = useMemo(() => [...peers].filter((p) => p.value != null).sort((a, b) => (b.value as number) - (a.value as number)), [peers])
  const missing = peers.length - sorted.length
  const max = sorted[0]?.value ?? 0
  const rankById = new Map<string, number>()
  sorted.forEach((p) => rankById.set(p.id, 1 + sorted.filter((q) => (q.value as number) > (p.value as number)).length))
  let rows = sorted
  let pinned: Peer | null = null
  if (compact && !all) {
    rows = sorted.slice(0, 5)
    const me = selected ? sorted.find((p) => p.id === selected) : null
    if (me && !rows.includes(me)) pinned = me
  }
  const row = (p: Peer) => (
    <li key={p.id}>
      <button type="button" onClick={() => onPick(p.id)} aria-current={p.id === selected ? 'true' : undefined}>
        <span className="c1-rank">{rankById.get(p.id)}</span>
        <span className="c1-rank-name">{p.name}</span>
        <span className="c1-rank-bar" aria-hidden="true">
          <span style={{ width: `${max ? Math.max(2, ((p.value as number) / (max as number)) * 100) : 0}%` }} />
        </span>
        <span className="c1-rank-val">{formatValue(p.value, metric.format)}</span>
      </button>
    </li>
  )
  return (
    <section className="c1-ranked" aria-labelledby="ranked-h">
      <h3 id="ranked-h" className="c1-h3">
        {title}
      </h3>
      <ol className="c1-ranked-list">{rows.map(row)}</ol>
      {pinned ? (
        <>
          <p className="c1-ranked-gap" aria-hidden="true">
            ⋯
          </p>
          <ol className="c1-ranked-list is-pinned" start={rankById.get(pinned.id)}>
            {row(pinned)}
          </ol>
        </>
      ) : null}
      {compact && sorted.length > 5 ? (
        <button type="button" className="c1-link-btn" onClick={() => setAll((a) => !a)} aria-expanded={all}>
          {all ? 'Show the top 5' : `Show all ${sorted.length}`}
        </button>
      ) : null}
      {missing > 0 ? <p className="c1-note">{missing} with no figure for this year {missing === 1 ? 'is' : 'are'} left out.</p> : null}
    </section>
  )
}

function ChoroMap({ shapes, values, breaks, selected, onPick, label, outline, fmt }: { shapes: Shape[]; values: Map<string, number | null>; breaks: number[]; selected: string | null; onPick: (id: string) => void; label: string; outline?: Shape | null; fmt: (v: number) => string }) {
  const { paths, outlinePath } = useMemo(() => {
    if (!shapes.length) return { paths: [] as { id: string; d: string; name: string }[], outlinePath: null }
    const fc = { type: 'FeatureCollection', features: outline ? [outline] : shapes }
    const proj = geoAlbersUsa().fitSize([W, H], fc)
    const path = geoPath(proj)
    return {
      paths: shapes.map((s) => ({ id: s.id, d: (path(s) as string | null) ?? '', name: s.name })).filter((p) => p.d),
      outlinePath: outline ? ((path(outline) as string | null) ?? null) : null,
    }
  }, [shapes, outline])
  const sel = paths.find((p) => p.id === selected)
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="c1-choro" role="img" aria-label={label}>
      {outlinePath ? <path d={outlinePath} fill="#f6f5f3" stroke="#a8a29e" strokeWidth={1.2} /> : null}
      {paths.map((p) => (
        <path key={p.id} d={p.d} fill={rampColor(values.get(p.id), breaks)} stroke="#fff" strokeWidth={0.6} onClick={() => onPick(p.id)} className="c1-choro-area">
          <title>{`${p.name}: ${values.get(p.id) == null ? 'no figure' : fmt(values.get(p.id) as number)}`}</title>
        </path>
      ))}
      {sel ? <path d={sel.d} fill="none" stroke="#1c1917" strokeWidth={2.2} pointerEvents="none" /> : null}
    </svg>
  )
}

function Legend({ breaks, metric }: { breaks: number[]; metric: LabMetric }) {
  if (!breaks.length) return null
  const f = metric.format
  const labels = VALUE_RAMP.map((_, i) => (i === 0 ? `Under ${formatValue(breaks[0], f)}` : i === VALUE_RAMP.length - 1 ? `${formatValue(breaks[i - 1], f)} or more` : `${formatValue(breaks[i - 1], f)} to ${formatValue(breaks[i], f)}`))
  return (
    <ul className="c1-legend" aria-label={`Map key: ${metric.label}`}>
      {VALUE_RAMP.map((c, i) => (
        <li key={c}>
          <span style={{ background: c }} aria-hidden="true" />
          {labels[i]}
        </li>
      ))}
      <li>
        <span style={{ background: NO_DATA }} aria-hidden="true" />
        No figure
      </li>
    </ul>
  )
}

export default function PlaceExplorer({ scope, sp, setParam, onPlace }: Props) {
  const phone = useMediaQuery('(max-width: 767px)')
  const manifest = useManifest()
  const trends = useStateTrends()
  const outlines = useOutlines(manifest.data)
  const metrics = labMetrics(manifest.data)
  const metric = metrics.find((m) => m.slug === sp.get('metric')) ?? metrics.find((m) => m.slug === DEFAULT_METRIC) ?? metrics[0]
  const years = trends.data?.vintages ?? []
  const latest = years[years.length - 1] ?? ''
  const year = years.includes(sp.get('year') ?? '') ? sp.get('year')! : latest
  const stateFips = scope.stateCode ? (FIPS_OF[scope.stateCode] ?? null) : null
  const countyTrends = useCountyTrends(stateFips)
  const needPlaces = Boolean(stateFips && (sp.get('county') || scope.city))
  const placeTrends = usePlaceTrends(needPlaces ? stateFips : null)
  const placeShapes = usePlaceShapes(manifest.data, needPlaces ? stateFips : null, outlines.counties.data)
  const metricId = useId()
  const yearId = useId()
  const placeId = useId()

  // The city asked for, matched to a Census place (incorporated places first), and the county its shape falls in.
  const cityPlace = useMemo(() => {
    if (!scope.city || !placeShapes.data) return null
    const n = normPlace(scope.city)
    const hits = placeShapes.data.filter((p) => normPlace(p.name) === n)
    return hits.find((p) => !/ CDP,/.test(p.name)) ?? hits[0] ?? null
  }, [scope.city, placeShapes.data])
  const countyParam = sp.get('county')
  const countyFips = countyParam && stateFips && countyParam.startsWith(stateFips) ? countyParam : (cityPlace?.county ?? null)
  const level: 'national' | 'state' | 'county' = !stateFips ? 'national' : countyFips ? 'county' : 'state'

  // Write the county the city's shape fell in back to the URL, so the breadcrumbs and a shared link carry it.
  useEffect(() => {
    if (scope.city && cityPlace?.county && !countyParam) setParam('county', cityPlace.county, true)
  }, [scope.city, cityPlace, countyParam, setParam])

  if (manifest.isError || trends.isError) return <p className="c1-empty">The Census figures couldn’t be loaded right now.</p>
  const findingCity = Boolean(scope.city && !countyParam && (placeShapes.isPending || outlines.counties.isPending))
  if (!metric || !trends.data || !outlines.states.data || findingCity) {
    return (
      <div className="c1-explorer is-loading" aria-busy="true">
        <p className="c1-note">{findingCity ? `Finding ${scope.city} and its county…` : 'Loading Census figures…'}</p>
      </div>
    )
  }

  const f = metric.format
  const statePeers: Peer[] = STATE_PEER_FIPS.map((fp) => {
    const row = trends.data.by_state[fp]
    return { id: fp, name: String(row?.NAME ?? STATE_FIPS_TO_CODE[fp]), value: seriesOf(row, metric)[year] ?? null }
  })
  const middle = median(statePeers.map((p) => p.value).filter((v): v is number => v != null))
  const middleName = 'the middle of all states'

  const countyRows = countyTrends.data?.byGeoid ?? {}
  const countyShapes = (outlines.counties.data ?? []).filter((c) => stateFips && c.id.startsWith(stateFips))
  const countyPeers: Peer[] = countyShapes.map((c) => ({ id: c.id, name: shortName(String(countyRows[c.id]?.NAME ?? c.properties.name ?? c.id)), value: seriesOf(countyRows[c.id], metric)[year] ?? null }))

  const placeRows = placeTrends.data?.byGeoid ?? {}
  const placeYears = placeTrends.data?.vintages ?? []
  const inCounty = (placeShapes.data ?? []).filter((p) => p.county === countyFips)
  // City figures exist for fewer years: one year for the whole county view, the closest to the year asked.
  const placeHasYear = (y: string) => inCounty.some((p) => seriesOf(placeRows[p.geoid], metric)[y] != null)
  const placeYear = placeYears.filter(placeHasYear).sort((a, b) => Math.abs(+a - +year) - Math.abs(+b - +year) || +b - +a)[0] ?? null
  const cityYearRuns = yearRuns(placeYears.filter(placeHasYear))
  const placeYearNote = placeYear && placeYear !== year ? `City figures exist for ${cityYearRuns}, so this shows ${placeYear}.` : null
  const placePeers: Peer[] = inCounty.map((p) => ({ id: p.geoid, name: shortName(p.name), value: placeYear ? (seriesOf(placeRows[p.geoid], metric)[placeYear] ?? null) : null }))

  const stateName = scope.stateName ?? ''
  const countyName = countyFips ? (countyPeers.find((c) => c.id === countyFips)?.name ?? 'County') : null
  const selectedCity = cityPlace && cityPlace.county === countyFips ? cityPlace.geoid : (sp.get('placeid') ?? null)

  // The region the card describes: the city, else the county, else the state, else the nation's middle.
  let region: Region | null = null
  let regionYearNote: string | null = null
  if (level === 'county' && selectedCity && placeRows[selectedCity]) {
    const row = placeRows[selectedCity]!
    const s = seriesOf(row, metric)
    const y = closestYear(s, year)
    const avail = Object.keys(s).filter((k) => s[k] != null)
    regionYearNote = y && y !== year ? `City figures exist for ${yearRuns(avail)}, so this shows ${y}.` : null
    const parentSeries = seriesOf(countyRows[countyFips!], metric)
    region = {
      id: selectedCity,
      name: shortName(String(row.NAME)),
      kindWord: `${placeKind(String(row.NAME))} in ${countyName}`,
      series: s,
      year: y,
      value: y ? (s[y] ?? null) : null,
      rank: y ? rankOf(inCounty.map((p) => ({ id: p.geoid, name: p.name, value: seriesOf(placeRows[p.geoid], metric)[y] ?? null })), selectedCity) : null,
      peerWord: `places in ${countyName}`,
      parent: y ? { name: countyName!, value: parentSeries[y] ?? null, year: y } : null,
    }
  } else if (level === 'county' && countyFips) {
    const s = seriesOf(countyRows[countyFips], metric)
    const y = closestYear(s, year)
    regionYearNote = y && y !== year ? `${countyName} has no figure for ${year}, so this shows ${y}.` : null
    region = {
      id: countyFips,
      name: countyName!,
      kindWord: `County in ${stateName}`,
      series: s,
      year: y,
      value: y ? (s[y] ?? null) : null,
      rank: y ? rankOf(countyShapes.map((c) => ({ id: c.id, name: c.id, value: seriesOf(countyRows[c.id], metric)[y] ?? null })), countyFips) : null,
      peerWord: `${stateName} counties`,
      parent: y ? { name: stateName, value: seriesOf(trends.data.by_state[stateFips!], metric)[y] ?? null, year: y } : null,
    }
  } else if (stateFips) {
    const s = seriesOf(trends.data.by_state[stateFips], metric)
    region = {
      id: stateFips,
      name: stateName,
      kindWord: 'State',
      series: s,
      year: s[year] != null ? year : null,
      value: s[year] ?? null,
      rank: rankOf(statePeers, stateFips),
      peerWord: 'states and DC',
      parent: { name: middleName, value: middle, year },
    }
  }

  const mapShapes = level === 'national' ? outlines.states.data.filter((s) => STATE_PEER_FIPS.includes(s.id)) : level === 'state' ? countyShapes : inCounty.map((p) => ({ ...p.shape, id: p.geoid, name: shortName(p.name) }))
  const peers = level === 'national' ? statePeers : level === 'state' ? countyPeers : placePeers
  const values = new Map(peers.map((p) => [p.id, p.value]))
  const breaks = quantileBreaks(peers.map((p) => p.value).filter((v): v is number => v != null))
  const countyOutline = level === 'county' ? (countyShapes.find((c) => c.id === countyFips) ?? null) : null
  const selectedOnMap = level === 'national' ? null : level === 'state' ? null : selectedCity
  const mapYear = level === 'county' ? placeYear : year

  const pickNational = (fips: string) => {
    const code = STATE_FIPS_TO_CODE[fips]
    if (code) onPlace(code, null, { view: 'numbers' })
  }
  const pickCounty = (fips: string) => onPlace(scope.stateCode, null, { view: 'numbers', county: fips })
  const pickPlace = (geoid: string) => {
    const p = inCounty.find((x) => x.geoid === geoid)
    if (p) onPlace(scope.stateCode, shortName(p.name), { view: 'numbers', county: countyFips })
  }
  const onPick = level === 'national' ? pickNational : level === 'state' ? pickCounty : pickPlace

  const fromAddress = (hit: GeocodeHit) => {
    const fips = FIPS_OF[hit.stateCode]
    const county = (outlines.counties.data ?? []).find((c) => fips && c.id.startsWith(fips) && geoContains(c, [hit.lon, hit.lat]))
    onPlace(hit.stateCode, hit.city, { view: 'numbers', county: county?.id ?? null })
  }

  const loadingLevel = (level !== 'national' && countyTrends.isPending) || (level === 'county' && (placeTrends.isPending || placeShapes.isPending))
  const listTitle =
    level === 'national'
      ? `States, highest first · ${year}`
      : level === 'state'
        ? `${stateName} counties, highest first · ${year}`
        : `Cities and towns in ${countyName}, highest first${placeYear ? ` · ${placeYear}` : ''}`
  const mapLabel = `${metric.label}, ${mapYear ?? year}, by ${level === 'national' ? 'state' : level === 'state' ? `county in ${stateName}` : `city and town in ${countyName}`}. The ranked list has every figure.`
  const pickerOptions = [...peers].sort((a, b) => a.name.localeCompare(b.name))
  const explorerLink = `/data-explorer/map/us/${year}/${metric.derived ? metric.derived.num : metric.slug}`
  const placeLabel = scope.level === 'city' ? scope.city! : (countyName ?? stateName)

  return (
    <div className="c1-explorer">
      <div className="c1-explorer-controls">
        <div className="c1-field">
          <label htmlFor={metricId}>Measure</label>
          <select id={metricId} value={metric.slug} onChange={(e) => setParam('metric', e.target.value, true)}>
            {GROUP_ORDER.map((g) => {
              const ms = metrics.filter((m) => m.group === g)
              return ms.length ? (
                <optgroup key={g} label={g}>
                  {ms.map((m) => (
                    <option key={m.slug} value={m.slug}>
                      {m.label}
                    </option>
                  ))}
                </optgroup>
              ) : null
            })}
          </select>
        </div>
        <div className="c1-field is-year">
          <label htmlFor={yearId}>Year</label>
          <select id={yearId} value={year} onChange={(e) => setParam('year', e.target.value, true)}>
            {[...years].reverse().map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
        </div>
        <div className="c1-field is-place">
          <label htmlFor={placeId}>{level === 'national' ? 'State' : level === 'state' ? 'County' : 'City or town'}</label>
          <select id={placeId} value={level === 'national' ? '' : level === 'state' ? '' : (selectedCity ?? '')} onChange={(e) => e.target.value && onPick(e.target.value)}>
            <option value="">{level === 'national' ? 'Choose a state' : level === 'state' ? 'Choose a county' : 'Choose a city or town'}</option>
            {pickerOptions.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>
        <div className="c1-explorer-address">
          <AddressSearch onPlace={fromAddress} size="md" label="Jump to your address" placeholder="Address or city" cta="Go" />
        </div>
      </div>

      <nav aria-label="Place" className="c1-crumbs">
        <ol>
          <li>
            {level === 'national' ? (
              <span aria-current="page">United States</span>
            ) : (
              <button type="button" onClick={() => onPlace(null, null, { view: 'numbers' })}>
                United States
              </button>
            )}
          </li>
          {stateFips ? (
            <li>
              {level === 'state' ? (
                <span aria-current="page">{stateName}</span>
              ) : (
                <button type="button" onClick={() => onPlace(scope.stateCode, null, { view: 'numbers' })}>
                  {stateName}
                </button>
              )}
            </li>
          ) : null}
          {countyFips && countyName ? (
            <li>
              {selectedCity ? (
                <button type="button" onClick={() => onPlace(scope.stateCode, null, { view: 'numbers', county: countyFips })}>
                  {countyName}
                </button>
              ) : (
                <span aria-current="page">{countyName}</span>
              )}
            </li>
          ) : null}
          {selectedCity && region ? (
            <li>
              <span aria-current="page">{region.name}</span>
            </li>
          ) : null}
        </ol>
      </nav>

      {level === 'county' && scope.city && !cityPlace && !placeShapes.isPending ? (
        <p className="c1-fig-scope is-wider">The Census has no city or town named {scope.city} in {stateName}, so this shows {countyName}.</p>
      ) : null}

      <div className="c1-explorer-grid">
        <div className="c1-explorer-map">
          <p className="c1-map-title">
            {metric.label}, {mapYear ?? year}
            <span>
              {' '}
              · by {level === 'national' ? 'state' : level === 'state' ? 'county' : 'city and town'}
            </span>
          </p>
          {level === 'county' && placeYearNote ? <p className="c1-fig-scope is-wider">{placeYearNote}</p> : null}
          {loadingLevel ? (
            <div className="c1-map-skel" aria-hidden="true" />
          ) : mapShapes.length ? (
            <ChoroMap shapes={mapShapes as Shape[]} values={values} breaks={breaks} selected={selectedOnMap} onPick={onPick} label={mapLabel} outline={countyOutline} fmt={(v) => formatValue(v, f)} />
          ) : (
            <p className="c1-empty">No city or town shapes on record for {countyName}.</p>
          )}
          <Legend breaks={breaks} metric={metric} />
          {level === 'national' ? <p className="c1-note">Pick a state on the map, in the list or in the menu above to see its counties.</p> : null}
          {level === 'state' ? <p className="c1-note">Pick a county to see its cities and towns.</p> : null}
        </div>
        <div className="c1-explorer-side">
          {region ? (
            <RegionCard
              r={region}
              metric={metric}
              askedYear={year}
              years={years}
              tables={metricTables(metric, manifest.data)}
              yearNote={regionYearNote}
              links={
                <>
                  <Link className="c1-btn is-quiet" to={explorerLink}>
                    Open the full data explorer
                  </Link>
                  <Link className="c1-btn is-quiet" to={`${LAB}/map${scopeQuery(scope, { view: 'decided' })}`}>
                    What {placeLabel} is deciding
                  </Link>
                </>
              }
            />
          ) : (
            <section className="c1-region" aria-labelledby="region-h">
              <p className="c1-eyebrow">United States</p>
              <h3 id="region-h" className="c1-region-name">
                {metric.label}
              </h3>
              <p className="c1-region-metric">Middle of all states, counting DC, {year}</p>
              <p className="c1-region-value">{formatValue(middle, f)}</p>
              <p className="c1-note">There is no single national figure in these files, so this is the middle value of the 50 states and DC.</p>
              <p className="c1-source">Source: U.S. Census Bureau, American Community Survey 5-year estimates, {metricTables(metric, manifest.data)}.</p>
              <div className="c1-region-links">
                <Link className="c1-btn is-quiet" to={explorerLink}>
                  Open the full data explorer
                </Link>
              </div>
            </section>
          )}
          {!loadingLevel ? <RankedList peers={peers} selected={level === 'county' ? selectedCity : null} onPick={onPick} metric={metric} title={listTitle} compact={phone} /> : null}
        </div>
      </div>
    </div>
  )
}
