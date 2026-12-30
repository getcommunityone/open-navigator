import { Suspense, lazy, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import usePrefersReducedMotion from '../../hooks/usePrefersReducedMotion'
import { albersPoint, type Feat } from '../../lib/dotMatrix'
import { COUNTRY_FRAME } from '../../utils/heroZoom'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { LOCATIONS_COUNTY_FILL } from '../home/locationsLayer'
import { featPath } from '../home/StoryStatesMap'
import { frameKey, useFlyingFrame } from '../home/useFlyingFrame'
import LoadError from '../loading/LoadError'
import { PointMarks, PointStreet } from '../stance/PointLayer'
import SiteMarks, { StateSiteBubbles, type SiteMark } from '../stance/SiteMarks'
import { areaKey } from '../stance/areaKey'
import { POINT_LAYERS, pointMarks, pointStateBubbles, pointStateKey, usePointGroups } from '../stance/pointLayers'
import { APPROXIMATE_LINE, STREET_OUTLINES_CREDIT, isApproximate } from '../stance/siteDetails'
import { JOB_STATE_BUBBLE_KEY, SHELTER_STATE_BUBBLE_KEY, STATE_BUBBLE_FILL, STATE_BUBBLE_KEY, featCentre, layerClusterKey, siteLayerKey, spreadBubbles } from '../stance/siteMarkers'
import { OUTLINE_KEY_LABEL, OUTLINE_STROKE } from '../stance/siteStreet'
import { useChartWidth } from '../stance/useChartWidth'
import type { PlacesMap } from './placesMaps'
import { countyNames, lonLatBox, marksIn, stepToCounty, stepToPoint, stepToSite, stepToSites, type Step } from './placesZoom'
import { pointLayerFor, type PlacesData } from './usePlacesData'

// Leaflet loads only when a reader comes close (#2563).
const loadStreets = () => import('../stance/SiteStreetMap')
const SiteStreetMap = lazy(loadStreets)

/** A numbered circle stays readable on a phone: the map's 12-unit step grows as the map is drawn narrower. */
export const bubbleUnit = (drawnWidth: number): number => Math.min(20, Math.max(12, (12 * 620) / Math.max(1, drawnWidth)))
/** Two pins closer than this many marks' units are drawn as one number. */
const NEAR = 3

const nameOf = (code: string) => STATE_CODE_TO_NAME[code] ?? code

interface Props {
  m: PlacesMap
  data: PlacesData
  states: readonly Feat[]
  /** The open state, its shape and its counties (none until they load), and the steps taken into it, the state's own first. */
  code: string | null
  outline: Feat | null
  counties: readonly Feat[]
  steps: readonly Step[]
  /** The open state's sites on the drawing; empty for a layer the server groups. */
  marks: readonly SiteMark[]
  hover: string | null
  onHover: (code: string) => void
  onOpen: (code: string) => void
  onStep: (next: Step) => void
  onBack: () => void
  onWhole: () => void
  title: string
  support: string | null
  caption: string
  bar: ReactNode
  children?: ReactNode
}

/**
 * The places we hold a location for, on one drawing of the country that the camera moves over (#5638): a numbered circle a
 * state, then that state's pins on its counties, closer with each press, and the streets with their building shapes last.
 * The number is the count, so no shape is ever shaded (#5631).
 */
export default function PlacesPinsMap({ m, data, states, code, outline, counties, steps, marks, hover, onHover, onOpen, onStep, onBack, onWhole, title, support, caption, bar, children }: Props) {
  const { ref, width } = useChartWidth<HTMLDivElement>(700)
  const svg = useRef<SVGSVGElement>(null)
  const top = steps[steps.length - 1] ?? null
  /** Where a press starts from: the closest view of the drawing, under any streets. */
  const at = [...steps].reverse().find((s) => !s.street) ?? null
  const frame = code && top ? top.frame : COUNTRY_FRAME
  // React keeps the first frame; the camera moves the real attribute from there.
  const [first] = useState(frame)
  const [landed, setLanded] = useState<string | null>(null)
  const here = frameKey(frame)
  const flying = landed != null && landed !== here
  useFlyingFrame(svg, frame, usePrefersReducedMotion(), true, {
    onSettled: () => setLanded(here),
    onFrame: (now, target) => svg.current?.style.setProperty('--cam', String(now / target)),
  })

  const byCode = useMemo(() => new Map(states.map((f) => [STATE_FIPS_TO_CODE[f.id] ?? '', f])), [states])
  const layer = pointLayerFor(m.layer)

  // The country: one numbered circle a state.
  const unit = bubbleUnit(width)
  const bubbles = useMemo(() => {
    const centreOf = (c: string) => {
      const f = byCode.get(c)
      return f ? featCentre(f) : null
    }
    return spreadBubbles(pointStateBubbles(data.states, centreOf, unit), 1)
  }, [data.states, byCode, unit])
  const undrawn = code ? 0 : data.total(null) - bubbles.reduce((a, b) => a + b.n, 0)

  // A state: map units to a screen pixel, so a pin is the same size in Rhode Island, in Texas and at every step.
  const px = frame[2] / Math.max(240, width)
  const close = steps.length > 1
  const part = useMemo(() => (close && layer ? lonLatBox(frame) : null), [close, layer, frame])
  const groups = usePointGroups(layer, layer ? code : null, px, part)
  const points = useMemo(() => (layer && code && groups.data ? pointMarks(layer, groups.data.groups, albersPoint, px * 7) : []), [layer, code, groups.data, px])
  // Only what the view shows: a pin past its edge can't be seen, so a keyboard shouldn't land on it.
  const shownSites = useMemo(() => marksIn(marks, { frame, county: null }), [marks, frame])
  const shownPoints = useMemo(() => marksIn(points, { frame, county: null }), [points, frame])
  const names = useMemo(() => (close ? countyNames(counties, frame, px, layer ? shownPoints : shownSites.map((k) => ({ x: k.x, y: k.y, r: px * 12 }))) : []), [close, counties, frame, px, layer, shownPoints, shownSites])

  const street = flying ? undefined : top?.street
  const [outlines, setOutlines] = useState(0)
  useEffect(() => {
    if (!street) setOutlines(0)
  }, [street])
  useEffect(() => {
    if (code && !layer) void loadStreets()
  }, [code, layer])
  // The mark that was pressed is gone after the move, so a keyboard reader lands on the way back.
  const back = useRef<HTMLButtonElement>(null)
  const depth = steps.length
  const lastDepth = useRef(depth)
  useEffect(() => {
    if (depth > lastDepth.current && depth > 1) back.current?.focus({ preventScroll: true })
    lastDepth.current = depth
  }, [depth])

  const countKey = layer ? { ...POINT_LAYERS[layer].nationalKey, color: STATE_BUBBLE_FILL } : m.layer === 'jobs' ? JOB_STATE_BUBBLE_KEY : m.layer === 'shelters' ? SHELTER_STATE_BUBBLE_KEY : STATE_BUBBLE_KEY
  const pinKey: LegendItem[] = layer ? pointStateKey(layer, shownPoints) : siteLayerKey(shownSites, px * 7 * NEAR, layerClusterKey({ jobLayer: m.layer === 'jobs', shelterLayer: m.layer === 'shelters' }))
  const legend: LegendItem[] = code
    ? [...pinKey, areaKey(code), ...(street?.kind === 'sites' && outlines > 0 ? [{ key: 'site-outline', label: OUTLINE_KEY_LABEL, color: OUTLINE_STROKE, shape: 'box' as const }] : [])]
    : [countKey, areaKey(null)]
  const scope = code ? nameOf(code) : 'the United States'
  const button = 'min-h-11 rounded bg-white px-3 text-sm font-semibold text-teal-800 shadow'
  const centre = street?.kind === 'sites' ? street.centre : null

  return (
    <ChartFrame titleAs="h2" titleClassName="!font-sans !text-[17px]" legendClassName="!mt-2" title={title} titleSupport={support} caption={caption} legend={legend}>
      {/* The streets need more height than a phone's map gives them. */}
      <div ref={ref} className="relative" style={street ? { minHeight: 420 } : undefined}>
        <svg ref={svg} viewBox={first.join(' ')} className="block h-auto w-full overflow-hidden" role="group" aria-label={title} data-places-map={code ? 'state' : 'nation'} data-places-step={code ? depth : 0}>
          <g strokeLinejoin="round">
            {[...byCode].map(([c, f]) =>
              code ? (
                c === code ? null : <path key={f.id} d={featPath(f)} fill="none" stroke="#d6d3d1" strokeWidth={0.8} vectorEffect="non-scaling-stroke" pointerEvents="none" />
              ) : (
                <path key={f.id} d={featPath(f)} data-state={c} fill={HOUSE_THEME.neutral} stroke="#57534e" strokeOpacity={0.55} strokeWidth={0.8} vectorEffect="non-scaling-stroke" style={{ cursor: 'pointer' }} onMouseEnter={() => onHover(c)} onClick={() => onOpen(c)} />
              ),
            )}
            {!code && hover && byCode.get(hover) ? <path d={featPath(byCode.get(hover)!)} fill="none" stroke="#1c1917" strokeWidth={2} vectorEffect="non-scaling-stroke" pointerEvents="none" /> : null}
            {code && outline ? (
              <>
                <path d={featPath(outline)} fill={LOCATIONS_COUNTY_FILL} />
                {counties.map((f) => {
                  const next = at ? stepToCounty(f, at) : null
                  return (
                    <path key={f.id} d={featPath(f)} data-county={f.id} fill={LOCATIONS_COUNTY_FILL} stroke="#ffffff" strokeWidth={1.25} vectorEffect="non-scaling-stroke" style={next ? { cursor: 'zoom-in' } : undefined} onClick={next ? () => onStep(next) : undefined}>
                      <title>{f.name}</title>
                    </path>
                  )
                })}
                <path d={featPath(outline)} fill="none" stroke="#44403c" strokeWidth={1.6} vectorEffect="non-scaling-stroke" pointerEvents="none" />
                {top?.county ? <path d={featPath(top.county)} fill="none" stroke="#1c1917" strokeWidth={2} vectorEffect="non-scaling-stroke" pointerEvents="none" /> : null}
              </>
            ) : null}
          </g>
          {/* Not pressable on the way: a press is for what the reader sees once the camera stops. */}
          <g data-flying-marks="" pointerEvents={flying ? 'none' : undefined}>
            {!code ? (
              <StateSiteBubbles bubbles={bubbles} unit={unit} nameOf={nameOf} onEnter={onHover} onPick={onOpen} />
            ) : at ? (
              <>
                {names.map((n) => (
                  <text key={n.id} x={n.x} y={n.y} data-county-name="" data-mark="" textAnchor="middle" dominantBaseline="central" pointerEvents="none" fill="#44403c" stroke="#ffffff" strokeWidth={px * 3} strokeLinejoin="round" style={{ transformOrigin: `${n.x}px ${n.y}px`, fontSize: px * 13, fontWeight: 600, paintOrder: 'stroke', fontFamily: "'Source Sans 3', system-ui, sans-serif" }}>
                    {n.name}
                  </text>
                ))}
                {layer ? (
                  <PointMarks layer={layer} marks={shownPoints} unit={px * 7} onPick={(p) => onStep(stepToPoint(p, at))} />
                ) : (
                  <SiteMarks
                    marks={shownSites}
                    unit={px * 7}
                    near={NEAR}
                    onPick={(picked) => {
                      const one = marks.find((k) => k.site.id === picked[0]?.id)
                      if (one) onStep(stepToSite(one.site, [one.x, one.y], at))
                    }}
                    onCluster={(members, box) => onStep(stepToSites(members, box, at, px * 7 * NEAR))}
                  />
                )}
              </>
            ) : null}
          </g>
        </svg>
        {layer && code && groups.isPending ? (
          <p role="status" className="absolute left-1/2 top-2 -translate-x-1/2 rounded bg-white px-3 py-1 text-sm text-slate-800 shadow">
            Loading the pins…
          </p>
        ) : null}
        {layer && code && groups.isError ? (
          <div className="absolute inset-x-4 top-2 rounded bg-white p-2 shadow">
            <LoadError what="the pins" onRetry={() => void groups.refetch()} />
          </div>
        ) : null}
        {layer && code && street?.kind === 'points' ? <PointStreet layer={layer} stateCode={code} scopeLabel={scope} focus={street.focus} /> : null}
        {street?.kind === 'sites' ? (
          <Suspense
            fallback={
              <p role="status" className="absolute left-1/2 top-2 -translate-x-1/2 rounded bg-white px-3 py-1 text-sm text-slate-800 shadow">
                Loading the streets…
              </p>
            }
          >
            <div className="absolute inset-0 z-10 bg-white" data-street-drill="">
              {/* One place opens at its own pin, with its details there. */}
              <SiteStreetMap key={centre?.id ?? 'group'} sites={marks.map((k) => k.site)} fitSites={street.fit} centreSiteId={centre?.id ?? null} focusSiteId={centre?.id ?? null} scopeLabel={scope} height="100%" onOutlineCount={setOutlines} />
            </div>
          </Suspense>
        ) : null}
        {depth > 1 ? (
          <div className="absolute right-2 top-2 z-[1001] flex flex-wrap justify-end gap-2">
            <button ref={back} type="button" className={button} data-map-back="" onClick={onBack}>
              ← Back
            </button>
            {depth > 2 || top?.street ? (
              <button type="button" className={button} onClick={onWhole}>
                Show all of {scope}
              </button>
            ) : null}
          </div>
        ) : null}
      </div>
      {street?.kind === 'sites' && outlines > 0 ? <p className="mt-1 text-[11px] text-slate-600">{STREET_OUTLINES_CREDIT}</p> : null}
      {centre && isApproximate(centre.coordinatePrecision) ? <p className="mt-1 text-[13px] text-slate-700">{APPROXIMATE_LINE}.</p> : null}
      {undrawn > 0 ? (
        <p className="mt-1 text-[13px] text-slate-600" data-places-undrawn="">
          {undrawn.toLocaleString('en-US')} {undrawn === 1 ? m.one : m.many} in the total {undrawn === 1 ? 'is' : 'are'} not on this map: in a U.S. territory, or listed without a state.
        </p>
      ) : null}
      {children}
      <div className="mt-2">{bar}</div>
    </ChartFrame>
  )
}
