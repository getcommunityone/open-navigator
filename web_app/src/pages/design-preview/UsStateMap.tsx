// A geographic choropleth of the states (#2034): real state outlines (us-atlas, the same file as the data explorer's
// national map), each filled by its value, with Alaska and Hawaii inset by the Albers USA projection. Every state is a
// focusable button, so the map works by keyboard as well as by pointer; the ranked list or picker beside it remains
// the alternative for screen-reader and phone users.
import { useMemo, useState, type KeyboardEvent } from 'react'
import { geoAlbersUsa, geoPath } from 'd3-geo'
import { feature as topoFeature } from 'topojson-client'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { useCensusManifest, useCountyTopology } from './placeExplorerData'

const STATES_TOPO = 'https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json'
const W = 640
const H = 400

interface StateShape {
  code: string
  name: string
  f: unknown
}

export default function UsStateMap({
  fillOf,
  labelOf,
  selected,
  onSelect,
  title,
}: {
  /** CSS fill for a state code. */
  fillOf: (code: string) => string
  /** Accessible and hover text for a state code, e.g. "Alabama, $64,000". */
  labelOf: (code: string, name: string) => string
  selected: string | null
  onSelect: (code: string) => void
  title: string
}) {
  const manifest = useCensusManifest()
  const url = manifest.data?.state_topo_cdn || (manifest.isError ? STATES_TOPO : undefined)
  const topo = useCountyTopology(url, Boolean(url))
  const [hover, setHover] = useState<string | null>(null)

  const geo = useMemo(() => {
    if (!topo.data) return null
    const fc = topoFeature(topo.data, topo.data.objects.states) as unknown as { features: { id: string; properties: { name: string } }[] }
    const shapes: StateShape[] = fc.features
      .map((f) => ({ code: STATE_FIPS_TO_CODE[String(f.id).padStart(2, '0')] ?? '', name: f.properties.name, f }))
      .filter((s) => s.code && s.code !== 'PR')
    const proj = geoAlbersUsa().fitExtent([[6, 6], [W - 6, H - 6]], { type: 'FeatureCollection', features: shapes.map((s) => s.f) })
    return { path: geoPath(proj), shapes }
  }, [topo.data])

  if (topo.isError) return <p className="c1-empty">The state map couldn't load. The list beside it has the same numbers.</p>
  if (!geo) return <div className="c1-skel" style={{ aspectRatio: `${W} / ${H}` }} />

  const key = (e: KeyboardEvent, code: string) => {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      onSelect(code)
    }
  }
  // Draw the chosen and hovered states last so their outlines sit on top.
  const order = [...geo.shapes].sort((a, b) => rankOf(a.code) - rankOf(b.code))
  function rankOf(code: string) {
    return code === selected ? 2 : code === hover ? 1 : 0
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="c1-usmap" role="group" aria-label={title}>
      {order.map((s) => {
        const on = s.code === selected
        const hot = s.code === hover
        return (
          <path
            key={s.code}
            d={geo.path(s.f as never) ?? ''}
            fill={fillOf(s.code)}
            stroke={on ? 'var(--c1-civic)' : hot ? 'var(--c1-ink)' : '#ffffff'}
            strokeWidth={on ? 2.4 : hot ? 1.6 : 0.8}
            strokeLinejoin="round"
            role="button"
            tabIndex={0}
            aria-label={labelOf(s.code, s.name)}
            aria-pressed={on}
            onClick={() => onSelect(s.code)}
            onKeyDown={(e) => key(e, s.code)}
            onMouseEnter={() => setHover(s.code)}
            onMouseLeave={() => setHover(null)}
            onFocus={() => setHover(s.code)}
            onBlur={() => setHover(null)}
          >
            <title>{labelOf(s.code, s.name)}</title>
          </path>
        )
      })}
    </svg>
  )
}
