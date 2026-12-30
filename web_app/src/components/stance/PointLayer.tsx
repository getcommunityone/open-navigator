import { Suspense, lazy, useId, type KeyboardEvent, type MouseEvent } from 'react'
import { countLabel } from './clusterMapMath'
import HowCalculated from './HowCalculated'
import { POINT_LAYERS, type PointCreditLine, type PointLayer, type PointMark, type PointStates, type StreetFocus } from './pointLayers'

// Leaflet loads only when a reader opens the street map, so the page's first load stays light (#2563).
const STREET_MAP = {
  venues: lazy(() => import('./VenueClusterMap')),
  crashes: lazy(() => import('./CrashClusterMap')),
  health: lazy(() => import('./HealthClusterMap')),
  cameras: lazy(() => import('./CameraClusterMap')),
  fire_ems: lazy(() => import('./StationClusterMap').then((m) => ({ default: m.FireEmsStationMap }))),
  police: lazy(() => import('./StationClusterMap').then((m) => ({ default: m.PoliceStationMap }))),
} as const

/**
 * A locations layer's marks on a state's county shapes (#3978), drawn as the data center sites are (`SiteMarks`): a counted
 * circle where places crowd, a small mark for one place. `unit` is about 7 screen pixels.
 */
export function PointMarks({ layer, marks, unit, onPick }: { layer: PointLayer; marks: readonly PointMark[]; unit: number; onPick: (m: PointMark) => void }) {
  const shadowId = useId()
  const { kinds } = POINT_LAYERS[layer]
  return (
    <g data-point-layer={layer}>
      <defs>
        <filter id={shadowId} x="-50%" y="-50%" width="200%" height="200%">
          <feDropShadow dx="0" dy={unit * 0.15} stdDeviation={unit * 0.25} floodColor="#000000" floodOpacity="0.35" />
        </filter>
      </defs>
      {marks.map((m) => {
        const k = kinds[m.kind]!
        const one = m.count === 1
        const { r } = m
        const text = countLabel(m.count)
        const shape = { fill: k.color, stroke: '#ffffff', strokeWidth: unit * (one ? 0.25 : 0.35), filter: `url(#${shadowId})` }
        const act = (e: MouseEvent | KeyboardEvent) => {
          e.stopPropagation()
          onPick(m)
        }
        return (
          <g
            key={m.key}
            data-point-kind={m.kind}
            data-point-count={m.count}
            role="button"
            tabIndex={0}
            aria-label={m.title}
            data-mark=""
            style={{ cursor: 'pointer', transformOrigin: `${m.x}px ${m.y}px` }}
            onClick={act}
            onKeyDown={(e) => {
              if (e.key !== 'Enter' && e.key !== ' ') return
              e.preventDefault()
              act(e)
            }}
          >
            <title>{m.title}</title>
            {k.shape === 'square' ? <rect x={m.x - r * 0.88} y={m.y - r * 0.88} width={r * 1.76} height={r * 1.76} {...shape} /> : <circle cx={m.x} cy={m.y} r={r} {...shape} />}
            {!one && (
              <text x={m.x} y={m.y} textAnchor="middle" dominantBaseline="central" fill={k.ink ?? '#ffffff'} pointerEvents="none" style={{ fontSize: Math.min(r * 0.95, (r * 1.7) / (0.52 * text.length)), fontWeight: 700, fontFamily: "'Source Sans 3', system-ui, sans-serif" }}>
                {text}
              </text>
            )}
          </g>
        )
      })}
    </g>
  )
}

/** The plain line over the map ("8,275 people died in road crashes mapped in Georgia …") with its ⓘ. */
export function PointLine({ layer, states, stateCode }: { layer: PointLayer; states: PointStates | undefined; stateCode: string | null }) {
  const line = states?.line(stateCode)
  if (!line) return null
  return (
    <span className="text-sm text-stone-800" data-point-line={layer}>
      {line.text} <HowCalculated caption={{ basis: line.basis }} />
    </span>
  )
}

/** Over the map while its places load, when they can't be, or when there are none. Nothing once they are drawn. */
export function PointStatus({ layer, query, scopeLabel, drawn }: { layer: PointLayer; query: { isPending: boolean; isError: boolean; data?: { available: boolean }; refetch: () => unknown }; scopeLabel: string; drawn: number }) {
  const { things } = POINT_LAYERS[layer]
  const lower = things.charAt(0).toLowerCase() + things.slice(1)
  if (drawn > 0 && !query.isError) return null
  const kind = query.isError ? 'error' : query.isPending ? 'loading' : 'empty'
  return (
    <div role={kind === 'error' ? 'alert' : 'status'} data-point-status={kind} className="absolute left-1/2 top-2 z-10 -translate-x-1/2 rounded bg-white px-3 py-1 text-sm text-stone-800 shadow">
      {kind === 'loading' ? (
        `Loading ${lower} for ${scopeLabel}…`
      ) : kind === 'error' ? (
        <>
          {things} could not be loaded right now.{' '}
          <button type="button" className="folio-link-btn" onClick={() => void query.refetch()}>
            Try again
          </button>
        </>
      ) : query.data?.available ? (
        `No ${lower} are mapped in ${scopeLabel}.`
      ) : (
        `${things} are not available yet.`
      )}
    </div>
  )
}

/** Who the places come from, under the map. */
export function PointCredit({ layer }: { layer: PointLayer }) {
  const { credit } = POINT_LAYERS[layer]
  const lines = Array.isArray(credit) ? credit : [credit as PointCreditLine]
  return (
    <>
      {lines.map((c) => (
        <span key={c.href} className="stance-note block" data-point-credit={layer}>
          {c.label} <a href={c.href}>{c.text}</a>
          {c.after}
        </span>
      ))}
    </>
  )
}

/** The street map over the county map after a click on a mark, with the way back (#2563). */
export function PointStreet({ layer, stateCode, scopeLabel, focus, onBack }: { layer: PointLayer; stateCode: string; scopeLabel: string; focus: StreetFocus; /** Left out when the map around it draws its own way back. */ onBack?: () => void }) {
  const StreetMap = STREET_MAP[layer]
  return (
    <div className="absolute inset-0 z-10 bg-white" data-street-drill={layer}>
      <Suspense fallback={<p className="stance-note" role="status">Loading the street map…</p>}>
        <StreetMap stateCode={stateCode} scopeLabel={scopeLabel} focus={focus} height="100%" />
      </Suspense>
      {onBack ? (
        <button type="button" className="folio-link-btn absolute right-2 top-2 z-[1000] rounded bg-white px-2 py-0.5 text-sm shadow" data-street-back="" onClick={onBack}>
          ← Back to {scopeLabel}
        </button>
      ) : null}
    </div>
  )
}
