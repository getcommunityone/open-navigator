import { useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { geoMercator, geoAlbersUsa, geoPath, geoCentroid, geoContains } from 'd3-geo'
import type { Feature, FeatureCollection, Geometry } from 'geojson'
import { Link } from 'react-router-dom'
import { groupMetricsForBrowser } from '../../../utils/censusMetricGroups'
import { colorFromT, metricToDisplayT } from '../../../utils/censusMapTransforms'
import { DATA_EXPLORER_MAP_BASE, mapPathPlace, mapPathState, mapPathUs } from '../../../utils/dataExplorerPaths'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import {
  COUNTY_TOPO,
  STATE_TOPO,
  cityShownYear,
  featuresFromTopo,
  fipsOf,
  median,
  rowName,
  seriesValue,
  shortPlaceName,
  type CensusManifest,
  type TrendFile,
} from './census'
import { formatDelta, formatMeasure, ordinal } from './format'
import { useLabPlace } from './place'

interface Row {
  id: string
  name: string
  value: number | null
  rank: number | null
  tied: boolean
}

function withRanks(rows: Row[]): Row[] {
  const ranked = rows
    .filter((row) => row.value != null)
    .sort((a, b) => (b.value ?? 0) - (a.value ?? 0))
  let rank = 0
  let last: number | null = null
  ranked.forEach((row, index) => {
    if (row.value !== last) rank = index + 1
    last = row.value
    row.rank = rank
    row.tied = ranked.some((other) => other !== row && other.value === row.value)
  })
  return rows
}

function ExplorerMap({
  features,
  values,
  selected,
  national,
  onPick,
}: {
  features: Feature<Geometry>[]
  values: Map<string, number | null>
  selected: string | null
  national: boolean
  onPick: (id: string) => void
}) {
  const width = 640
  const height = national ? 400 : 460
  const nums = [...values.values()].filter((value): value is number => value != null)
  const min = nums.length ? Math.min(...nums) : 0
  const max = nums.length ? Math.max(...nums) : 1
  const collection = { type: 'FeatureCollection' as const, features }
  const projection = (national ? geoAlbersUsa() : geoMercator()).fitExtent(
    [
      [8, 8],
      [width - 8, height - 8],
    ],
    collection,
  )
  const path = geoPath(projection)
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="h-auto w-full" role="img" aria-label="Map of the measure. Darker blue is a higher figure. The list beside the map has the same places.">
      {features.map((item) => {
        const id = String(item.properties?.labId ?? item.id ?? '')
        const value = values.get(id) ?? null
        const d = path(item) ?? ''
        if (!d) return null
        return (
          <path
            key={id}
            d={d}
            fill={value == null ? '#e7e5e4' : colorFromT(metricToDisplayT(value, min, max, 'linear'))}
            stroke={id === selected ? '#1c1917' : '#ffffff'}
            strokeWidth={id === selected ? 2 : 0.6}
            className="cursor-pointer"
            onClick={() => onPick(id)}
          >
            <title>{String(item.properties?.name ?? item.properties?.NAME ?? id)}</title>
          </path>
        )
      })}
    </svg>
  )
}

function Sparkline({
  points,
  format,
}: {
  points: { year: string; value: number | null }[]
  format: string
}) {
  const known = points.filter((point): point is { year: string; value: number } => point.value != null)
  if (known.length < 2) return <p className="text-sm text-stone-700">Not enough years to draw a line.</p>
  const low = Math.min(...known.map((point) => point.value))
  const high = Math.max(...known.map((point) => point.value))
  const width = 280
  const height = 72
  const xOf = (index: number) => 6 + (index / Math.max(1, points.length - 1)) * (width - 12)
  const yOf = (value: number) => 8 + (1 - (value - low) / (high - low || 1)) * (height - 16)
  let d = ''
  let drawing = false
  points.forEach((point, index) => {
    if (point.value == null) {
      drawing = false
      return
    }
    d += `${drawing ? 'L' : 'M'}${xOf(index).toFixed(1)},${yOf(point.value).toFixed(1)} `
    drawing = true
  })
  const label = `From ${formatMeasure(known[0]!.value, format)} in ${known[0]!.year} to ${formatMeasure(known[known.length - 1]!.value, format)} in ${known[known.length - 1]!.year}. The line runs from ${formatMeasure(low, format)} to ${formatMeasure(high, format)}. Gaps are years with no figure.`
  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="mt-2 h-16 w-full max-w-xs" role="img" aria-label={label}>
      <path d={d.trim()} fill="none" stroke="#1d4ed8" strokeWidth="2" />
    </svg>
  )
}

export default function PlaceExplorer() {
  const place = useLabPlace()
  const manifest = useQuery({
    queryKey: ['lab-grok', 'manifest'],
    queryFn: async () => {
      const response = await fetch('/data/census-map/manifest.json')
      if (!response.ok) throw new Error('manifest')
      return (await response.json()) as CensusManifest
    },
    staleTime: 30 * 60_000,
  })
  const stateTrends = useQuery({
    queryKey: ['lab-grok', 'state-trends'],
    queryFn: async () => {
      const response = await fetch('/data/census-map/state_trends.json')
      if (!response.ok) throw new Error('states')
      return (await response.json()) as TrendFile
    },
    staleTime: 30 * 60_000,
  })
  const fips = fipsOf(place.stateCode)
  const countyTrends = useQuery({
    queryKey: ['lab-grok', 'county-trends', fips],
    enabled: Boolean(fips),
    queryFn: async () => {
      const response = await fetch(`/data/census-map/county_trends_${fips}.json`)
      if (!response.ok) throw new Error('counties')
      return (await response.json()) as TrendFile
    },
    staleTime: 30 * 60_000,
  })
  const placeTrends = useQuery({
    queryKey: ['lab-grok', 'place-trends', fips],
    enabled: Boolean(fips),
    queryFn: async () => {
      const response = await fetch(`/data/census-map/place_trends_${fips}.json`)
      if (!response.ok) throw new Error('places')
      return (await response.json()) as TrendFile
    },
    staleTime: 30 * 60_000,
  })
  const stateTopo = useQuery({
    queryKey: ['lab-grok', 'state-topo'],
    queryFn: async () => {
      const response = await fetch(manifest.data?.state_topo_cdn || STATE_TOPO)
      if (!response.ok) throw new Error('state topo')
      return response.json()
    },
    staleTime: 24 * 60 * 60_000,
  })
  const countyTopo = useQuery({
    queryKey: ['lab-grok', 'county-topo'],
    enabled: Boolean(fips),
    queryFn: async () => {
      const response = await fetch(manifest.data?.county_topo_cdn || COUNTY_TOPO)
      if (!response.ok) throw new Error('county topo')
      return response.json()
    },
    staleTime: 24 * 60 * 60_000,
  })
  const placeGeo = useQuery({
    queryKey: ['lab-grok', 'place-geo', fips, manifest.data?.vintage],
    enabled: Boolean(fips && place.countyGeoid && manifest.data?.vintage),
    queryFn: async () => {
      const response = await fetch(`/data/census-map/${manifest.data!.vintage}/place_${fips}.geojson`)
      if (!response.ok) throw new Error('place geo')
      return (await response.json()) as FeatureCollection
    },
    staleTime: 24 * 60 * 60_000,
  })

  const years = (stateTrends.data?.vintages ?? []).map(String)
  const chosenYear = place.year && years.includes(place.year) ? place.year : years[years.length - 1] || manifest.data?.vintage || '2024'
  const metric = manifest.data?.metrics.find((item) => item.slug === place.metric) ?? manifest.data?.metrics.find((item) => item.slug === 'median_household_income')
  const slug = metric?.slug ?? 'median_household_income'
  const format = metric?.format ?? 'count'
  const groups = manifest.data ? groupMetricsForBrowser(manifest.data.metrics) : []
  const level: 'nation' | 'state' | 'county' = !place.stateCode ? 'nation' : place.countyGeoid ? 'county' : 'state'

  const model = useMemo(() => {
    if (!stateTrends.data?.by_state || !metric) return null
    const stateRows: Row[] = Object.entries(stateTrends.data.by_state)
      .filter(([id]) => id !== '72')
      .map(([id, row]) => ({
        id: STATE_FIPS_TO_CODE[id] ?? id,
        name: rowName(row) || (STATE_CODE_TO_NAME[STATE_FIPS_TO_CODE[id] ?? ''] ?? id),
        value: seriesValue(row, slug, chosenYear),
        rank: null,
        tied: false,
      }))
    withRanks(stateRows)
    const stateValues = stateRows.map((row) => row.value).filter((value): value is number => value != null)
    const middle = median(stateValues)
    const dcIncluded = stateRows.some((row) => row.id === 'DC' && row.value != null)

    if (level === 'nation') {
      return { rows: stateRows, middle, dcIncluded, shownYear: chosenYear, yearNote: null as string | null, parentName: null as string | null, parentValue: null as number | null }
    }
    const stateRow = stateTrends.data.by_state[fips ?? '']
    const stateValue = seriesValue(stateRow, slug, chosenYear)
    if (level === 'state') {
      const rows: Row[] = Object.entries(countyTrends.data?.byGeoid ?? {}).map(([id, row]) => ({
        id,
        name: shortPlaceName(rowName(row)) || id,
        value: seriesValue(row, slug, chosenYear),
        rank: null,
        tied: false,
      }))
      withRanks(rows)
      return { rows, middle, dcIncluded, shownYear: chosenYear, yearNote: null, parentName: place.stateName, parentValue: stateValue }
    }
    const countyRow = countyTrends.data?.byGeoid?.[place.countyGeoid ?? '']
    const countyValueAt = (year: string) => seriesValue(countyRow, slug, year)
    const placeRowsAll = Object.entries(placeTrends.data?.byGeoid ?? {})
    const countyFeature = featuresFromTopo(countyTopo.data ?? { objects: {} }, 'counties').find(
      (item) => String(item.id).padStart(5, '0') === place.countyGeoid,
    )
    const inCounty = (geoid: string) => {
      if (!countyFeature || !placeGeo.data) return false
      const shape = placeGeo.data.features.find((item) => String(item.id ?? item.properties?.GEOID ?? '').padStart(7, '0') === geoid.padStart(7, '0'))
      if (!shape) return false
      const center = geoCentroid(shape)
      return Number.isFinite(center[0]) && geoContains(countyFeature, center)
    }
    const shown = cityShownYear(chosenYear, ['2009', '2010', '2011', '2012', '2022'])
    const rows: Row[] = placeRowsAll
      .filter(([id]) => Boolean(placeGeo.data) && inCounty(id))
      .map(([id, row]) => ({
        id,
        name: shortPlaceName(rowName(row)) || id,
        value: seriesValue(row, slug, shown.year),
        rank: null,
        tied: false,
      }))
    withRanks(rows)
    return {
      rows,
      middle,
      dcIncluded,
      shownYear: shown.year,
      yearNote: shown.year === chosenYear ? null : shown.note,
      parentName: shortPlaceName(rowName(countyRow)) || 'the county',
      parentValue: countyValueAt(shown.year),
    }
  }, [chosenYear, countyTopo.data, countyTrends.data, fips, level, metric, place.countyGeoid, place.stateName, placeGeo.data, placeTrends.data, slug, stateTrends.data])

  const features = useMemo(() => {
    const tag = (item: Feature<Geometry>, id: string): Feature<Geometry> => ({
      ...item,
      id,
      properties: { ...(item.properties ?? {}), labId: id },
    })
    if (level === 'nation' && stateTopo.data) {
      return featuresFromTopo(stateTopo.data, 'states')
        .map((item) => tag(item, String(item.id).padStart(2, '0')))
        .filter((item) => String(item.id) !== '72')
    }
    if (level === 'state' && countyTopo.data && fips) {
      return featuresFromTopo(countyTopo.data, 'counties')
        .map((item) => tag(item, String(item.id).padStart(5, '0')))
        .filter((item) => String(item.id).startsWith(fips))
    }
    if (level === 'county' && placeGeo.data && countyTopo.data && place.countyGeoid) {
      const countyFeature = featuresFromTopo(countyTopo.data, 'counties').find((item) => String(item.id).padStart(5, '0') === place.countyGeoid)
      if (!countyFeature) return []
      return placeGeo.data.features.flatMap((item) => {
        const center = geoCentroid(item)
        if (!Number.isFinite(center[0]) || !geoContains(countyFeature, center)) return []
        const id = String(item.id ?? item.properties?.GEOID ?? '').replace(/\D/g, '').padStart(7, '0')
        return [tag(item, id)]
      })
    }
    return []
  }, [countyTopo.data, fips, level, place.countyGeoid, placeGeo.data, stateTopo.data])

  const valueMap = useMemo(() => {
    const map = new Map<string, number | null>()
    if (!model) return map
    if (level === 'nation') {
      for (const row of model.rows) {
        const id = fipsOf(row.id)
        if (id) map.set(id, row.value)
      }
    } else if (level === 'county') {
      for (const row of model.rows) map.set(row.id.padStart(7, '0'), row.value)
    } else {
      for (const row of model.rows) map.set(row.id, row.value)
    }
    return map
  }, [level, model])

  if (manifest.isError || stateTrends.isError) {
    return <p className="mt-4">The Census figures could not be loaded.</p>
  }
  if (!metric || !model) return <p className="mt-4">Loading Census figures…</p>

  const selectedId =
    level === 'nation' ? place.stateCode : level === 'state' ? place.countyGeoid : model.rows.find((row) => place.city && row.name.toLowerCase() === place.city.toLowerCase())?.id ?? null
  const selected = model.rows.find((row) => row.id === selectedId) ?? null
  const peers = model.rows.filter((row) => row.value != null).length
  const top = model.rows.filter((row) => row.rank != null).sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99)).slice(0, 5)
  const pinned = selected && !top.some((row) => row.id === selected.id) ? selected : null
  const seriesRow = (() => {
    if (!selected) return undefined
    if (level === 'nation') return stateTrends.data?.by_state?.[fipsOf(selected.id) ?? '']
    if (level === 'state') return countyTrends.data?.byGeoid?.[selected.id]
    return placeTrends.data?.byGeoid?.[selected.id]
  })()
  const sparkPoints = years.map((year) => {
    if (level === 'county' && !['2009', '2010', '2011', '2012', '2022'].includes(year)) return { year, value: null }
    return { year, value: seriesValue(seriesRow, slug, year) }
  })
  const current = selected ? seriesValue(seriesRow, slug, model.shownYear) : null
  const earlierYear = years.filter((year) => year < model.shownYear && seriesValue(seriesRow, slug, year) != null).slice(-1)[0]
  const earlier = earlierYear ? seriesValue(seriesRow, slug, earlierYear) : null
  const change = current != null && earlier != null ? current - earlier : null
  const parentDelta = current != null && model.parentValue != null ? current - model.parentValue : null
  const explorerHref =
    level === 'nation'
      ? mapPathUs(DATA_EXPLORER_MAP_BASE, model.shownYear, slug)
      : level === 'state' && fips
        ? mapPathState(DATA_EXPLORER_MAP_BASE, fips, model.shownYear, slug)
        : fips
          ? mapPathPlace(DATA_EXPLORER_MAP_BASE, fips, model.shownYear, slug)
          : mapPathUs(DATA_EXPLORER_MAP_BASE, model.shownYear, slug)
  const meetingParams = new URLSearchParams({ types: 'meetings' })
  if (place.stateCode) meetingParams.set('state', place.stateCode)
  if (place.city) meetingParams.set('city', place.city)

  const pick = (id: string) => {
    if (level === 'nation') {
      const code = STATE_FIPS_TO_CODE[id.padStart(2, '0')]
      if (code) place.setPlace(code, null)
      return
    }
    if (level === 'state') {
      place.patch({ county: id, city: null })
      return
    }
    const row = model.rows.find((item) => item.id === id || item.id.padStart(7, '0') === id.padStart(7, '0'))
    if (row) place.patch({ city: row.name })
  }

  const list = (rows: Row[]) =>
    rows.map((row) => (
      <li key={row.id}>
        <button
          type="button"
          className={`flex w-full items-baseline justify-between gap-3 rounded-lg px-2 py-2 text-left ${row.id === selectedId ? 'bg-stone-100' : ''}`}
          onClick={() => pick(level === 'nation' ? fipsOf(row.id) ?? row.id : row.id)}
        >
          <span>
            <span className="font-semibold">{row.name}</span>
            {row.rank != null && (
              <span className="mt-0.5 block text-xs text-stone-700">
                {row.tied ? 'tied for ' : ''}
                {ordinal(row.rank)} of {peers}
                {level === 'nation' ? `, counting DC` : ''}
              </span>
            )}
          </span>
          <span className="font-mono text-sm">{row.value == null ? '—' : formatMeasure(row.value, format)}</span>
        </button>
      </li>
    ))

  return (
    <div>
      <div className="flex flex-wrap items-end gap-3">
        <label className="block">
          <span className="font-mono text-xs uppercase tracking-wide text-stone-700">Measure</span>
          <select
            className="mt-1 h-12 max-w-full rounded-lg border border-stone-300 bg-white px-3"
            value={slug}
            onChange={(event) => place.patch({ metric: event.target.value })}
          >
            {groups.map((group) => (
              <optgroup key={group.id} label={group.shortTitle || group.title}>
                {group.metrics.map((item) => (
                  <option key={item.slug} value={item.slug}>
                    {item.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </select>
        </label>
        <label className="block">
          <span className="font-mono text-xs uppercase tracking-wide text-stone-700">Year</span>
          <select
            className="mt-1 h-12 rounded-lg border border-stone-300 bg-white px-3"
            value={model.shownYear}
            onChange={(event) => place.patch({ year: event.target.value })}
          >
            {years.map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
          </select>
        </label>
      </div>
      {model.yearNote && <p className="mt-3 max-w-xl text-sm font-semibold text-stone-900">{model.yearNote}</p>}
      {model.yearNote && <p className="mt-3 max-w-xl text-sm font-semibold text-stone-900">{model.yearNote}</p>}
      <nav aria-label="Place" className="mt-4 flex flex-wrap items-center gap-2 text-sm">
        <button type="button" className="font-semibold text-primary-700 underline" onClick={() => place.setPlace(null, null)}>
          United States
        </button>
        {place.stateCode && (
          <>
            <span aria-hidden="true">/</span>
            <button type="button" className="font-semibold text-primary-700 underline" onClick={() => place.patch({ county: null, city: null })}>
              {place.stateName}
            </button>
          </>
        )}
        {place.countyGeoid && (
          <>
            <span aria-hidden="true">/</span>
            <button type="button" className="font-semibold text-primary-700 underline" onClick={() => place.patch({ city: null })}>
              {model.parentName && level === 'county' ? model.parentName : 'County'}
            </button>
          </>
        )}
        {place.city && level === 'county' && (
          <>
            <span aria-hidden="true">/</span>
            <span className="font-semibold">{place.city}</span>
          </>
        )}
      </nav>
      <p className="mt-2 text-sm font-semibold text-stone-800">
        Scope: {place.city ? `${place.city}, ${place.stateName}` : place.countyGeoid ? `${model.parentName}, ${place.stateName}` : place.label}
        {model.yearNote ? ` · ${model.yearNote}` : ` · ${model.shownYear}`}
      </p>
      <div className="mt-4 grid items-start gap-4 lg:grid-cols-[minmax(0,1.4fr)_minmax(16rem,0.8fr)]">
        <div className="rounded-2xl border border-stone-200 bg-white p-3">
          {features.length === 0 ? <p>Loading the map…</p> : <ExplorerMap features={features} values={valueMap} selected={level === 'nation' ? fipsOf(place.stateCode) : level === 'county' ? selectedId?.padStart(7, '0') ?? null : selectedId} national={level === 'nation'} onPick={pick} />}
          <p className="mt-2 text-sm text-stone-700">Darker blue is a higher figure. Blue is not a stance. Grey has no figure for this year.</p>
        </div>
        <div className="rounded-2xl border border-stone-200 bg-white p-4">
          {selected && current != null ? (
            <>
              <h3 className="font-display text-2xl">{selected.name}</h3>
              <p className="mt-2 font-mono text-3xl">{formatMeasure(current, format)}</p>
              <p className="text-sm text-stone-700">{metric.label}, {model.shownYear}</p>
              {selected.rank != null && (
                <p className="mt-3 text-sm font-semibold">
                  {selected.tied ? 'Tied for ' : ''}
                  {ordinal(selected.rank)} of {peers}
                  {level === 'nation' ? ' states, counting DC' : level === 'state' ? ' counties' : ' places in this county'}
                </p>
              )}
              {level === 'nation' && model.middle != null && (
                <p className="mt-2 text-sm">
                  Middle of all states, counting DC: {formatMeasure(model.middle, format)}. This state is {formatDelta(current - model.middle, format)}.
                </p>
              )}
              {level !== 'nation' && parentDelta != null && model.parentValue != null && (
                <p className="mt-2 text-sm">
                  {model.parentName}: {formatMeasure(model.parentValue, format)}. This place is {formatDelta(parentDelta, format)}.
                </p>
              )}
              {change != null && earlierYear && (
                <p className="mt-2 text-sm">
                  From {earlierYear} to {model.shownYear}: {formatDelta(change, format)}
                  {format === 'currency' ? ', not adjusted for inflation' : ''}.
                </p>
              )}
              <Sparkline points={sparkPoints} format={format} />
            </>
          ) : (
            <p>Choose a place on the map or in the list. {level === 'nation' && model.middle != null ? `Middle of all states, counting DC: ${formatMeasure(model.middle, format)}.` : ''}</p>
          )}
          <h3 className="mt-4 font-mono text-xs uppercase tracking-wide text-stone-700">Ranked list</h3>
          <ol className="mt-1 hidden max-h-[28rem] overflow-auto lg:block">{list(model.rows.filter((row) => row.rank != null).sort((a, b) => (a.rank ?? 99) - (b.rank ?? 99)))}</ol>
          <ol className="mt-1 lg:hidden">
            {list(top)}
            {pinned && (
              <>
                <li className="px-2 pt-2 text-xs font-semibold uppercase text-stone-700">Your place</li>
                {list([pinned])}
              </>
            )}
          </ol>
          <label className="mt-3 block lg:hidden">
            <span className="font-mono text-xs uppercase tracking-wide text-stone-700">All places</span>
            <select
              className="mt-1 h-12 w-full rounded-lg border border-stone-300 bg-white px-3"
              value={selectedId ?? ''}
              onChange={(event) => pick(level === 'nation' ? fipsOf(event.target.value) ?? '' : event.target.value)}
            >
              <option value="">Choose</option>
              {model.rows.map((row) => (
                <option key={row.id} value={row.id}>
                  {row.name}
                </option>
              ))}
            </select>
          </label>
          <p className="mt-4 text-sm">
            Source: U.S. Census Bureau, American Community Survey, {model.shownYear}
            {format === 'currency' ? '. Dollar figures are not adjusted for inflation' : ''}.
          </p>
          <p className="mt-2 flex flex-col gap-1 text-sm">
            <Link className="font-semibold text-primary-700 underline" to={explorerHref}>
              Open the full data explorer
            </Link>
            <Link className="font-semibold text-primary-700 underline" to={`/search?${meetingParams.toString()}`}>
              Meetings in {place.city || place.stateName || 'the United States'}
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
