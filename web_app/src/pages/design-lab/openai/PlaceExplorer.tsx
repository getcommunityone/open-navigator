// The place explorer (#2115): one measure and one year, United States → state (counties) → county (its cities and towns),
// a ranked list beside the map that does the same job, and a region card with rank, comparison, change and source.
import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { geoAlbersUsa, geoPath } from 'd3-geo'
import { useMediaQuery } from '../../../hooks/useMediaQuery'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import {
  DEFAULT_METRIC,
  FIPS_OF_CODE,
  LAB_METRICS,
  METRIC_GROUPS,
  STATE_PEER_FIPS,
  closestYear,
  countyShortName,
  findPlace,
  fmtDelta,
  fmtMetric,
  labMetric,
  middleOfStates,
  placeShortName,
  rankPeers,
  tableOf,
  useCountyTrends,
  useManifest,
  useOutlines,
  usePlaceCounties,
  usePlaceShapes,
  usePlaceTrends,
  useStateTrends,
  valueOf,
  yearRanges,
  yearsWithValue,
  type CensusRow,
  type GeoFeature,
  type LabMetric,
  type Ranked,
} from './census'
import { Skeleton } from './parts'
import { ordinal } from './text'

const RAMP = ['#e8f0fa', '#c4d7ee', '#8fb4dd', '#5a8bc6', '#2f62a6', '#173f7a']
const NO_DATA = '#e7e5e4'
const ALBERS = geoAlbersUsa().scale(1300).translate([487.5, 305])
const PATH = geoPath(ALBERS)

type Level = 'nation' | 'state' | 'county'

interface Region {
  kind: 'nation' | 'state' | 'county' | 'city'
  name: string
  value: number | null
  year: string
  yearNote: string | null
  rank: { rank: number; of: number; peers: string } | null
  parent: { name: string; value: number | null } | null
  series: (number | null)[]
}

function bins(values: number[]): number[] {
  if (values.length < 2) return []
  const s = [...values].sort((a, b) => a - b)
  return [1, 2, 3, 4, 5].map((i) => s[Math.min(s.length - 1, Math.floor((i * s.length) / RAMP.length))]!)
}
const colorFor = (v: number | null, cuts: number[]) => {
  if (v == null) return NO_DATA
  let i = 0
  while (i < cuts.length && v >= cuts[i]!) i++
  return RAMP[Math.min(i, RAMP.length - 1)]!
}

function Sparkline({ years, values, m, label }: { years: string[]; values: (number | null)[]; m: LabMetric; label: string }) {
  const idx = values.map((v, i) => (v == null ? -1 : i)).filter((i) => i >= 0)
  if (idx.length < 2) return <p className="m-0 text-sm text-stone-600">Not enough years on record for a trend line.</p>
  const first = idx[0]!
  const last = idx[idx.length - 1]!
  const vs = idx.map((i) => values[i]!)
  const lo = Math.min(...vs)
  const hi = Math.max(...vs)
  const W = 240
  const H = 48
  const x = (i: number) => ((i - first) / Math.max(1, last - first)) * (W - 8) + 4
  const y = (v: number) => H - 6 - ((v - lo) / Math.max(1e-9, hi - lo)) * (H - 12)
  const segs: string[] = []
  let cur = ''
  for (let i = first; i <= last; i++) {
    const v = values[i]
    if (v == null) {
      if (cur) segs.push(cur)
      cur = ''
      continue
    }
    cur += `${cur ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
  }
  if (cur) segs.push(cur)
  const range = `${years[first]}–${years[last]}`
  const gaps = last - first + 1 > idx.length
  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" aria-label={`${label}, ${range}: from ${fmtMetric(m, values[first])} to ${fmtMetric(m, values[last])}${gaps ? ', with years missing' : ''}.`}>
        <line x1={4} x2={W - 4} y1={H - 2} y2={H - 2} stroke="#d6d3d1" />
        {segs.map((d) => (
          <path key={d} d={d} fill="none" stroke="#2f62a6" strokeWidth={2} strokeLinejoin="round" />
        ))}
        {idx.map((i) => (
          <circle key={i} cx={x(i)} cy={y(values[i]!)} r={i === last ? 3.5 : 2} fill={i === last ? '#173f7a' : '#2f62a6'} />
        ))}
      </svg>
      <figcaption className="text-xs text-stone-600">
        <span className="flex justify-between">
          <span>{years[first]}</span>
          <span>{years[last]}</span>
        </span>
        {gaps && <span className="mt-1 block">Breaks in the line are years with no figure.</span>}
      </figcaption>
    </figure>
  )
}

interface Props {
  /** Where "Meetings in this place" goes for a state and city. */
  meetingsHref: (stateCode: string | null, city: string | null) => string
}

export default function PlaceExplorer({ meetingsHref }: Props) {
  const [sp, setSp] = useSearchParams()
  const phone = useMediaQuery('(max-width: 640px)')
  const [showAll, setShowAll] = useState(false)
  const stateCode = sp.get('state')?.toUpperCase() ?? null
  const fips = stateCode ? (FIPS_OF_CODE[stateCode] ?? null) : null
  const city = fips ? sp.get('city') : null
  const countyParam = fips ? sp.get('county') : null
  const m = labMetric(sp.get('metric') ?? DEFAULT_METRIC)

  const man = useManifest()
  const st = useStateTrends()
  const outlines = useOutlines(man.data?.county_topo_cdn)
  const ct = useCountyTrends(fips)
  const pt = usePlaceTrends(fips)
  const shapes = usePlaceShapes(fips, man.data?.vintage)
  const stateCounties = useMemo(() => outlines.data?.counties.filter((c) => fips && c.id.startsWith(fips)) ?? [], [outlines.data, fips])
  const placeCounty = usePlaceCounties(shapes.data, stateCounties.length ? stateCounties : undefined)

  const years = useMemo(() => st.data?.vintages ?? [], [st.data])
  const latest = years[years.length - 1] ?? '2024'
  const year = years.includes(sp.get('year') ?? '') ? sp.get('year')! : latest
  const place = findPlace(pt.data?.byGeoid, city)
  const countyId = countyParam ?? (place ? (placeCounty.get(place.id) ?? null) : null)
  const level: Level = countyId ? 'county' : fips ? 'state' : 'nation'

  const write = (patch: Record<string, string | null>) =>
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        for (const [k, v] of Object.entries(patch)) {
          if (v) n.set(k, v)
          else n.delete(k)
        }
        return n
      },
      { preventScrollReset: true },
    )
  const toNation = () => write({ state: null, county: null, city: null })
  const toState = (code: string) => write({ state: code, county: null, city: null })
  const toCounty = (id: string) => write({ county: id, city: null })
  const toCity = (name: string) => write({ city: name, ...(countyId ? { county: countyId } : {}) })

  const countyRows = ct.data?.byGeoid
  const placeRows = pt.data?.byGeoid
  const placesInCounty = useMemo(
    () => (countyId && shapes.data ? shapes.data.filter((p) => placeCounty.get(p.id) === countyId) : []),
    [countyId, shapes.data, placeCounty],
  )
  const placeYears = useMemo(() => {
    if (!placeRows) return []
    const ys = pt.data?.vintages ?? []
    return ys.filter((y) => placesInCounty.some((p) => valueOf(placeRows[p.id], m, y) != null))
  }, [placeRows, pt.data, placesInCounty, m])
  const placeYear = closestYear(year, placeYears)

  // The features drawn, their values, and the peers ranked beside the map.
  const view = useMemo(() => {
    if (level === 'nation') {
      const feats = (outlines.data?.states ?? []).filter((f) => STATE_PEER_FIPS.includes(f.id))
      const peers = rankPeers(feats.map((f) => ({ id: f.id, name: STATE_CODE_TO_NAME[STATE_FIPS_TO_CODE[f.id]!] ?? f.id, row: st.data?.by_state?.[f.id] })), m, year)
      return { feats, peers, valueOfFeat: (f: GeoFeature) => valueOf(st.data?.by_state?.[f.id], m, year), peerWord: 'states, counting DC' }
    }
    if (level === 'state') {
      const peers = rankPeers(stateCounties.map((f) => ({ id: f.id, name: countyShortName(countyRows?.[f.id]?.NAME) || String(f.properties.name ?? f.id), row: countyRows?.[f.id] })), m, year)
      return { feats: stateCounties, peers, valueOfFeat: (f: GeoFeature) => valueOf(countyRows?.[f.id], m, year), peerWord: `counties in ${STATE_CODE_TO_NAME[stateCode!]}` }
    }
    const py = placeYear ?? year
    const peers = rankPeers(placesInCounty.map((f) => ({ id: f.id, name: placeShortName(placeRows?.[f.id]?.NAME ?? f.properties.NAME), row: placeRows?.[f.id] })), m, py)
    return { feats: placesInCounty, peers, valueOfFeat: (f: GeoFeature) => valueOf(placeRows?.[f.id], m, py), peerWord: `cities and towns in ${countyShortName(countyRows?.[countyId!]?.NAME)}` }
  }, [level, outlines.data, st.data, m, year, stateCounties, countyRows, stateCode, placeYear, placesInCounty, placeRows, countyId])

  const cuts = useMemo(() => bins(view.peers.map((p) => p.value)), [view.peers])
  const countyFeat = countyId ? stateCounties.find((c) => c.id === countyId) : undefined

  const viewBox = useMemo(() => {
    const fs = level === 'county' ? (countyFeat ? [countyFeat] : []) : view.feats
    if (level === 'nation' || !fs.length) return '0 0 975 610'
    let x0 = Infinity
    let y0 = Infinity
    let x1 = -Infinity
    let y1 = -Infinity
    for (const f of fs) {
      const [[a, b], [c, d]] = PATH.bounds(f as never)
      x0 = Math.min(x0, a)
      y0 = Math.min(y0, b)
      x1 = Math.max(x1, c)
      y1 = Math.max(y1, d)
    }
    const pad = Math.max(x1 - x0, y1 - y0) * 0.04
    return `${x0 - pad} ${y0 - pad} ${x1 - x0 + 2 * pad} ${y1 - y0 + 2 * pad}`
  }, [level, view.feats, countyFeat])

  // The region the card speaks for: the city, else the county, else the state, else the nation.
  const region: Region | null = useMemo(() => {
    if (!st.data) return null
    const seriesOf = (row: CensusRow | null | undefined) => years.map((y) => valueOf(row, m, y))
    if (city && place && placeYear) {
      const avail = yearsWithValue(place.row, m, pt.data?.vintages ?? [])
      const shown = closestYear(year, avail) ?? placeYear
      const peers = rankPeers(placesInCounty.map((f) => ({ id: f.id, name: f.id, row: placeRows?.[f.id] })), m, shown)
      const me = peers.find((p) => p.id === place.id)
      return {
        kind: 'city',
        name: `${placeShortName(place.row.NAME)}, ${stateCode}`,
        value: valueOf(place.row, m, shown),
        year: shown,
        yearNote: shown !== year ? `City figures exist for ${yearRanges(avail)}, so this shows ${shown}.` : null,
        rank: me ? { rank: me.rank, of: peers.length, peers: view.peerWord } : null,
        parent: countyId ? { name: countyShortName(countyRows?.[countyId]?.NAME), value: valueOf(countyRows?.[countyId], m, shown) } : null,
        series: seriesOf(place.row),
      }
    }
    if (countyId && countyRows) {
      const peers = rankPeers(stateCounties.map((f) => ({ id: f.id, name: f.id, row: countyRows[f.id] })), m, year)
      const me = peers.find((p) => p.id === countyId)
      return {
        kind: 'county',
        name: `${countyShortName(countyRows[countyId]?.NAME)}, ${stateCode}`,
        value: valueOf(countyRows[countyId], m, year),
        year,
        yearNote: null,
        rank: me ? { rank: me.rank, of: peers.length, peers: `counties in ${STATE_CODE_TO_NAME[stateCode!]}` } : null,
        parent: { name: STATE_CODE_TO_NAME[stateCode!]!, value: valueOf(st.data.by_state?.[fips!], m, year) },
        series: seriesOf(countyRows[countyId]),
      }
    }
    if (fips) {
      const peers = rankPeers(STATE_PEER_FIPS.map((f) => ({ id: f, name: f, row: st.data!.by_state?.[f] })), m, year)
      const me = peers.find((p) => p.id === fips)
      return {
        kind: 'state',
        name: STATE_CODE_TO_NAME[stateCode!]!,
        value: valueOf(st.data.by_state?.[fips], m, year),
        year,
        yearNote: null,
        rank: me ? { rank: me.rank, of: peers.length, peers: 'states, counting DC' } : null,
        parent: { name: 'the middle of all states (counting DC)', value: middleOfStates(st.data, m, year) },
        series: seriesOf(st.data.by_state?.[fips]),
      }
    }
    return {
      kind: 'nation',
      name: 'The typical state',
      value: middleOfStates(st.data, m, year),
      year,
      yearNote: null,
      rank: null,
      parent: null,
      series: years.map((y) => middleOfStates(st.data, m, y)),
    }
  }, [st.data, years, m, city, place, placeYear, pt.data, year, placesInCounty, placeRows, stateCode, view.peerWord, countyId, countyRows, stateCounties, fips])

  const selectedId = level === 'county' ? (place?.id ?? null) : null
  const pick = (id: string) => {
    if (level === 'nation') toState(STATE_FIPS_TO_CODE[id]!)
    else if (level === 'state') toCounty(id)
    else toCity(placeShortName(placeRows?.[id]?.NAME ?? ''))
  }

  const loading = man.isPending || st.isPending || outlines.isPending || (fips && (ct.isPending || (level !== 'state' && (pt.isPending || shapes.isPending))))
  const failed = man.isError || st.isError || outlines.isError
  const cityMissing = Boolean(city && pt.data && !place)

  const ranked: Ranked[] = view.peers
  const cap = phone ? 5 : 12
  const listItems = !showAll ? ranked.filter((r, i) => i < cap || r.id === selectedId) : ranked
  const levelWord = level === 'nation' ? 'state' : level === 'state' ? 'county' : 'city or town'
  const shownYear = level === 'county' ? (placeYear ?? year) : year
  const table = tableOf(man.data, m)
  const change = (() => {
    if (!region) return null
    const vs = region.series
    const fi = vs.findIndex((v) => v != null)
    const li = years.indexOf(region.year)
    if (fi < 0 || li <= fi || vs[li] == null) return null
    const d = vs[li]! - vs[fi]!
    const pct = vs[fi] ? (d / vs[fi]!) * 100 : null
    return { from: years[fi]!, d, pct }
  })()

  return (
    <section aria-labelledby="lo-explorer-h" className="grid gap-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="grid gap-1 text-sm font-semibold">
          Measure
          <select className="lo-select" value={m.slug} onChange={(e) => write({ metric: e.target.value === DEFAULT_METRIC ? null : e.target.value })}>
            {METRIC_GROUPS.map((g) => (
              <optgroup key={g} label={g}>
                {LAB_METRICS.filter((x) => x.group === g).map((x) => (
                  <option key={x.slug} value={x.slug}>
                    {x.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>
        <label className="grid gap-1 text-sm font-semibold">
          Year
          <select className="lo-select" value={shownYear} onChange={(e) => write({ year: e.target.value === latest ? null : e.target.value })}>
            {[...(level === 'county' && placeYears.length ? placeYears : years)].reverse().map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </label>
        {ranked.length > 0 && (
          <label className="grid gap-1 text-sm font-semibold">
            Go to a {levelWord}
            <select className="lo-select" value="" onChange={(e) => e.target.value && pick(e.target.value)}>
              <option value="">Choose…</option>
              {[...ranked].sort((a, b) => a.name.localeCompare(b.name)).map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      <nav aria-label="Place levels" className="lo-crumbs text-sm">
        <ol className="m-0 flex list-none flex-wrap items-center gap-x-2 p-0">
          <li>{level === 'nation' ? <span aria-current="page" className="font-semibold">United States</span> : <button type="button" onClick={toNation}>United States</button>}</li>
          {stateCode && (
            <li className="flex items-center gap-2">
              <span aria-hidden="true">›</span>
              {level === 'state' ? <span aria-current="page" className="font-semibold">{STATE_CODE_TO_NAME[stateCode]}</span> : <button type="button" onClick={() => toState(stateCode)}>{STATE_CODE_TO_NAME[stateCode]}</button>}
            </li>
          )}
          {countyId && (
            <li className="flex items-center gap-2">
              <span aria-hidden="true">›</span>
              {city && place ? <button type="button" onClick={() => toCounty(countyId)}>{countyShortName(countyRows?.[countyId]?.NAME)}</button> : <span aria-current="page" className="font-semibold">{countyShortName(countyRows?.[countyId]?.NAME)}</span>}
            </li>
          )}
          {city && place && (
            <li className="flex items-center gap-2">
              <span aria-hidden="true">›</span>
              <span aria-current="page" className="font-semibold">{placeShortName(place.row.NAME)}</span>
            </li>
          )}
        </ol>
      </nav>
      {cityMissing && <p className="lo-widened m-0 w-fit">The Census files have no figures for {city}, so this shows {STATE_CODE_TO_NAME[stateCode!]}.</p>}

      {failed ? (
        <p className="lo-empty">The Census figures couldn’t be loaded right now.</p>
      ) : loading || !region ? (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]" aria-busy="true">
          <Skeleton h={420} />
          <Skeleton h={420} />
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_340px]">
          <div className="grid min-w-0 gap-4">
            <RegionCard region={region} years={years} m={m} change={change} table={table} meetingsHref={meetingsHref} stateCode={stateCode} city={city && place ? placeShortName(place.row.NAME) : null} />
            <figure className="lo-card lo-map m-0 p-3">
              <svg viewBox={viewBox} width="100%" role="img" aria-label={`Map of ${m.label.toLowerCase()} by ${levelWord}, ${shownYear}. The ranked list beside it has the same figures.`} style={{ maxHeight: 520 }}>
                {level === 'county' && countyFeat && <path d={PATH(countyFeat as never) ?? ''} fill="#f5f5f4" stroke="#78716c" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />}
                {view.feats.map((f) => {
                  const v = view.valueOfFeat(f)
                  const sel = level === 'county' && f.id === place?.id
                  return (
                    <path
                      key={f.id}
                      className="lo-area"
                      d={PATH(f as never) ?? ''}
                      fill={colorFor(v, cuts)}
                      stroke={sel ? '#1c1917' : '#ffffff'}
                      strokeWidth={sel ? 2.5 : 0.75}
                      vectorEffect="non-scaling-stroke"
                      onClick={() => pick(f.id)}
                    >
                      <title>{`${view.peers.find((p) => p.id === f.id)?.name ?? ''}: ${fmtMetric(m, v)}`}</title>
                    </path>
                  )
                })}
              </svg>
              <figcaption className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-stone-700">
                <span className="font-semibold">{m.label}, {shownYear}</span>
                {cuts.length > 0 && (
                  <span className="flex items-center gap-1" aria-label={`Lighter blue is lower, darker blue is higher, from ${fmtMetric(m, view.peers[view.peers.length - 1]?.value)} to ${fmtMetric(m, view.peers[0]?.value)}`}>
                    <span>{fmtMetric(m, view.peers[view.peers.length - 1]?.value)}</span>
                    {RAMP.map((c) => (
                      <span key={c} aria-hidden="true" style={{ width: 18, height: 10, background: c, display: 'inline-block' }} />
                    ))}
                    <span>{fmtMetric(m, view.peers[0]?.value)}</span>
                  </span>
                )}
                <span className="flex items-center gap-1">
                  <span aria-hidden="true" style={{ width: 10, height: 10, background: NO_DATA, display: 'inline-block' }} /> No figure
                </span>
                {level === 'county' && placeYear && placeYear !== year && <span>City figures exist for {yearRanges(placeYears)}, so the map shows {placeYear}.</span>}
              </figcaption>
            </figure>
          </div>
          <div className="lo-card min-w-0 p-3">
            <h3 id="lo-explorer-h" className="m-0 px-2 pb-1 pt-1 text-base font-bold">
              {view.peers.length > 0 ? `${view.peers.length} ${view.peerWord}, highest first` : `No figures for these ${levelWord === 'city or town' ? 'cities and towns' : `${levelWord === 'county' ? 'counties' : 'states'}`}`}
            </h3>
            <p className="m-0 px-2 pb-2 text-xs text-stone-600">
              {m.label}, {shownYear}. Pick one to {level === 'county' ? 'see its figures' : 'go a level down'}.
            </p>
            <ol className="m-0 grid list-none gap-0.5 p-0">
              {listItems.map((r, i) => {
                const gap = !showAll && i > 0 && r.rank - 1 > (listItems[i - 1]?.rank ?? 0)
                const top = view.peers[0]?.value ?? 1
                return (
                  <li key={r.id}>
                    {gap && (
                      <p className="m-0 px-2 py-1 text-center text-xs text-stone-600" aria-hidden="true">
                        ⋯
                      </p>
                    )}
                    <button type="button" className="lo-rank-row" aria-current={r.id === selectedId ? 'true' : undefined} onClick={() => pick(r.id)}>
                      <span className="lo-mono text-sm text-stone-600">{ordinal(r.rank)}</span>
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-semibold">{r.name}</span>
                        <span className="lo-bar mt-1 block" style={{ width: `${Math.max(4, (r.value / top) * 100)}%` }} aria-hidden="true" />
                      </span>
                      <span className="lo-mono text-sm">{fmtMetric(m, r.value)}</span>
                    </button>
                  </li>
                )
              })}
            </ol>
            {ranked.length > cap && (
              <button type="button" className="lo-btn lo-btn-quiet lo-btn-sm mt-2 w-full" aria-expanded={showAll} onClick={() => setShowAll((s) => !s)}>
                {showAll ? `Show the top ${cap}` : `Show all ${ranked.length}`}
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  )
}

function RegionCard({
  region,
  years,
  m,
  change,
  table,
  meetingsHref,
  stateCode,
  city,
}: {
  region: Region
  years: string[]
  m: LabMetric
  change: { from: string; d: number; pct: number | null } | null
  table: string | null
  meetingsHref: Props['meetingsHref']
  stateCode: string | null
  city: string | null
}) {
  const diff = region.parent?.value != null && region.value != null ? region.value - region.parent.value : null
  return (
    <div className="lo-card lo-card-lift grid gap-4 p-5 md:grid-cols-[minmax(0,1fr)_260px]">
      <div className="min-w-0">
        <p className="lo-eyebrow m-0">
          {m.label} · {region.year}
        </p>
        <h3 className="lo-display m-0 mt-1 text-2xl font-bold">{region.name}</h3>
        <p className="m-0 mt-2 flex flex-wrap items-baseline gap-x-2">
          <span className="lo-count text-4xl">{fmtMetric(m, region.value)}</span>
          <span className="text-sm text-stone-600">{region.kind === 'nation' ? 'the middle of the 50 states and DC, not a national total' : ''}</span>
        </p>
        {region.yearNote && <p className="lo-widened m-0 mt-2 w-fit">{region.yearNote}</p>}
        <ul className="m-0 mt-3 grid list-none gap-1 p-0 text-sm text-stone-800">
          {region.rank && (
            <li>
              <strong>
                {region.rank.rank > Math.ceil(region.rank.of / 2) ? `${ordinal(region.rank.of - region.rank.rank + 1)} lowest` : `${ordinal(region.rank.rank)} highest`} of {region.rank.of}
              </strong>{' '}
              {region.rank.peers}
            </li>
          )}
          {region.parent && diff != null && (
            <li>
              {diff === 0 ? 'The same as' : `${fmtDelta(m, diff)} ${diff > 0 ? 'higher' : 'lower'} than`} {region.parent.name} ({fmtMetric(m, region.parent.value)} in {region.year})
            </li>
          )}
          {change && (
            <li>
              {change.d === 0 ? `No change since ${change.from}` : `${change.d > 0 ? 'Up' : 'Down'} ${fmtDelta(m, change.d)}${change.pct != null && m.format !== 'percent' ? ` (${change.pct > 0 ? '+' : ''}${change.pct.toFixed(1)}%)` : ''} since ${change.from}`}
              {m.format === 'currency' ? ', not adjusted for inflation' : ''}
            </li>
          )}
        </ul>
        {m.note && <p className="m-0 mt-2 text-xs text-stone-600">{m.note}</p>}
      </div>
      <div className="grid content-start gap-3">
        <Sparkline years={years} values={region.series} m={m} label={`${m.label} in ${region.name}`} />
        <p className="m-0 text-xs text-stone-600">
          Source: U.S. Census Bureau, American Community Survey{table ? `, table ${table}` : ''}.
        </p>
        <div className="flex flex-wrap gap-2">
          <Link className="lo-cite" to={`/data-explorer/map/us/${region.year}/${m.derived ? m.derived.num : m.slug}`}>
            Full data explorer <span aria-hidden="true">→</span>
          </Link>
          {stateCode && (
            <Link className="lo-cite" to={meetingsHref(stateCode, city)}>
              Meetings in {city ?? STATE_CODE_TO_NAME[stateCode]} <span aria-hidden="true">→</span>
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}
