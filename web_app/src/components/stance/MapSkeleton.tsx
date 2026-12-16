import { useMemo } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO, fetchTopo, toFeats, type Feat } from '../../lib/dotMatrix'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import Bar from '../loading/Bar'
import { LoadingLine, OwnStatus, useLoadingLine } from '../loading/LoadingStatus'
import { SLOW_AFTER_MS } from '../loading/words'
import './MapSkeleton.css'

/** The national maps' box (the us-atlas Albers frame, 975 × 610). */
export const NATIONAL_MAP_ASPECT = 975 / 610

/**
 * A state's map box (width over height) from the national state shapes (the same cached query the national maps use), so a
 * state map's skeleton has the state's own shape box; about square until the shapes are known.
 */
export function useStateAspect(stateCode: string | null | undefined): number {
  const { data: topo } = useQuery({
    queryKey: ['us-atlas-states-albers'],
    queryFn: () => fetchTopo(STATES_ALBERS_TOPO),
    enabled: Boolean(stateCode),
    staleTime: 1000 * 60 * 60,
  })
  return useMemo(() => {
    if (!topo || !stateCode) return 1
    const f = toFeats(topo, 'states').find((x) => STATE_FIPS_TO_CODE[x.id] === stateCode)
    if (!f) return 1
    const w = f.bbox[2] - f.bbox[0]
    const h = f.bbox[3] - f.bbox[1]
    return h > 0 ? Math.min(3, Math.max(0.5, w / h)) : 1
  }, [topo, stateCode])
}

interface Props {
  /** Width over height of the map that will replace it, so nothing around it moves when it arrives. */
  aspect: number
  /** What is loading, when it isn't the place's meetings ("Loading shelter locations in Ohio"); also the slow line. */
  label?: string
  /** After this long, the spinner card with one plain "Loading …" line (#3406, #3687). */
  slowAfterMs?: number
  /** The load failed: the plain message and Try again at once, over the outline. */
  error?: boolean
  /** Try again; by default every query on the page that is showing refetches. */
  onRetry?: () => void
  /** A state's map (#2125): the box takes the size the finished map takes, `.stance-map-fit` (height capped by the screen, width from the shape). */
  fit?: boolean
  /** A drilled state (2-letter code): its outline and county lines draw as soon as the shapes are in (#3406). Absent: the states. */
  stateCode?: string | null
  /**
   * #3687: the home page's finished map has a title, controls and a key above it and notes below. Their room is held from the
   * first frame, so the map doesn't drop when they arrive. The sizes are in MapSkeleton.css, measured on the finished page.
   */
  reserve?: 'none' | 'home-national' | 'home-state'
}

const shapePath = (f: Feat): string =>
  f.polys.map((rings) => rings.map((ring) => 'M' + ring.map(([x, y]) => `${x!.toFixed(1)},${y!.toFixed(1)}`).join('L') + 'Z').join('')).join('')

/** The static geometry in the plain no-data colour: every state, or the drilled state's county lines. No readings, so no numbers. */
function useOutline(stateCode: string | null | undefined): { paths: string[]; viewBox: string } | null {
  const { data: states } = useQuery({ queryKey: ['us-atlas-states-albers'], queryFn: () => fetchTopo(STATES_ALBERS_TOPO), staleTime: 1000 * 60 * 60, retry: 1, retryDelay: 1500 })
  const { data: counties } = useQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: 1000 * 60 * 60, enabled: Boolean(stateCode) })
  return useMemo(() => {
    if (!states) return null
    const stateFeats = toFeats(states, 'states').filter((f) => f.id !== '72')
    if (!stateCode) return { paths: stateFeats.map(shapePath), viewBox: '0 0 975 610' }
    const fips = Object.entries(STATE_FIPS_TO_CODE).find(([, c]) => c === stateCode)?.[0]
    const st = stateFeats.find((f) => f.id === fips)
    if (!st) return null
    const own = counties && fips ? toFeats(counties, 'counties').filter((f) => f.id.startsWith(fips)) : []
    const [x0, y0, x1, y1] = st.bbox
    const pad = Math.max(x1 - x0, y1 - y0) * 0.04
    return { paths: own.length > 0 ? own.map(shapePath) : [shapePath(st)], viewBox: `${x0 - pad} ${y0 - pad} ${x1 - x0 + 2 * pad} ${y1 - y0 + 2 * pad}` }
  }, [states, counties, stateCode])
}

/**
 * The box a story or home map holds while its readings load (#1328, #3406, #3687). Once the static shapes are in, the box
 * draws them (the states, or the drilled state's county lines) in the kit's one grey, and a soft teal wave runs along the lines; the shading fills in
 * when the readings arrive. It holds no number, caption, legend or card. A slow load shows the kit's spinner and one plain line in a small card
 * ("Loading Georgia's meetings…"); a failure says so with Try again, over the still outline.
 */
export default function MapSkeleton({ aspect, label, slowAfterMs = SLOW_AFTER_MS, error = false, onRetry, fit = false, stateCode = null, reserve = 'none' }: Props) {
  const qc = useQueryClient()
  const outline = useOutline(stateCode)
  const place = stateCode ? STATE_CODE_TO_NAME[stateCode] ?? stateCode : null
  const line = label ? `${label}\u2026` : place ? `Loading ${place}\u2019s meetings\u2026` : 'Loading the meetings\u2026'
  const { showLine, ownStatus } = useLoadingLine({ text: line, slowAfterMs, active: !error })
  const retry = () => {
    if (onRetry) onRetry()
    else void qc.refetchQueries({ type: 'active' })
  }
  const held = reserve !== 'none'
  const box = (
    <div
      className={`map-skeleton${error ? ' is-stuck' : ''}${outline ? ' has-outline' : ''}`}
      style={{ aspectRatio: String(aspect) }}
      aria-busy={error ? undefined : 'true'}
      data-loading={error ? undefined : ''}
      data-testid="map-skeleton"
    >
      {outline ? (
        <svg className="map-skeleton-shapes" viewBox={outline.viewBox} preserveAspectRatio="xMidYMid meet" aria-hidden="true" data-testid="map-skeleton-shapes">
          {outline.paths.map((d, i) => (
            <path key={i} d={d} />
          ))}
        </svg>
      ) : null}
      {outline && !error ? (
        <div className="map-skeleton-wave" aria-hidden="true">
          <svg viewBox={outline.viewBox} preserveAspectRatio="xMidYMid meet">
            <path d={outline.paths.join('')} />
          </svg>
        </div>
      ) : null}
      {error ? (
        <div className="map-skeleton-msg ld-error" role="alert">
          <p>The map could not be loaded right now.</p>
          <button type="button" className="map-skeleton-retry" onClick={retry}>
            Try again
          </button>
        </div>
      ) : (
        <>
          <OwnStatus show={ownStatus} text={`${label ?? 'Loading the map'}\u2026`} />
          <LoadingLine show={showLine} text={line} className="ld-card ld-appear" />
        </>
      )}
    </div>
  )
  const sized = fit ? (
    <div className="stance-map-fit stance-map-fit--skeleton" style={{ ['--map-ar' as string]: aspect.toFixed(4) }}>
      {box}
    </div>
  ) : (
    box
  )
  if (!held) return sized
  return (
    <div className="map-skeleton-frame" data-reserve={reserve}>
      {!error && (
        <div className="map-skeleton-head ld-in">
          <Bar width="45%" title />
          <Bar width="70%" />
        </div>
      )}
      {sized}
    </div>
  )
}
