import { useMemo, useState, type ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import ChartFrame from '../chart/ChartFrame'
import MapSkeleton, { NATIONAL_MAP_ASPECT } from './MapSkeleton'
import HowCalculated from './HowCalculated'
import { COUNTIES_ALBERS_TOPO, NATIONAL_BBOX, STATES_ALBERS_TOPO, bboxOf, fetchTopo, toFeats, type Feat } from '../../lib/dotMatrix'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { fitFrame } from '../home/shapeMeasure'
import type { SurveyArea, TopicSurveyMap } from '../../api/topics'
import { areaReadout, formatPeriod, surveyFill, surveyRampFor, surveyHowText, surveyLegend, surveyRange, surveyScopeLabel, surveyTitle } from './surveyMap'

// The same cache keys the topic maps use, so a drill from the home map finds these shapes already loaded.
const countiesTopo = { queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: 1000 * 60 * 60, retry: 1 }
const statesTopo = { queryKey: ['us-atlas-states-albers'], queryFn: () => fetchTopo(STATES_ALBERS_TOPO), staleTime: 1000 * 60 * 60, retry: 1, retryDelay: 1500 }

const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const AR = NATIONAL_BBOX[2] / NATIONAL_BBOX[3]

const path = (f: Feat): string => f.polys.map((rings) => rings.map((ring) => 'M' + ring.map(([x, y]) => `${x!.toFixed(1)},${y!.toFixed(1)}`).join('L') + 'Z').join('')).join('')
const fipsKey = (a: Pick<SurveyArea, 'fips_code'>, level: string) => String(a.fips_code).padStart(level === 'county' ? 5 : 2, '0')

interface FrameProps {
  data: TopicSurveyMap
  /** The drilled state (2-letter), or null for the country. */
  stateCode: string | null
  /** The shapes to draw (the counties of the scope, or the states). */
  feats: Feat[]
  controls?: ReactNode
  labelledBy?: string
  /** Opens a state's own map (national view): offered next to the pointed area's reading, since a tap shows the value first. */
  onPickState?: ((code: string) => void) | null
}

/**
 * The Survey map's drawing and chrome (#3112), without the shape loading so a test can draw it from fixture rows. One hue,
 * light to dark on the measure's value; an area with no estimate stays plain, and the key says so.
 */
export function SurveyMapFrame({ data, stateCode, feats, controls, labelledBy, onPickState = null }: FrameProps) {
  const m = data.measure!
  const level = m.area_level
  const stateName = stateCode ? STATE_CODE_TO_NAME[stateCode] ?? stateCode : null
  const [active, setActive] = useState<string | null>(null)
  const byFips = useMemo(() => new Map(data.areas.map((a) => [fipsKey(a, level), a] as const)), [data.areas, level])
  const inScope = useMemo(() => (stateCode ? data.areas.filter((a) => a.state_code === stateCode) : data.areas), [data.areas, stateCode])
  // One colour scale, the whole country's, at every level: an area keeps the shade it had on the national map when the
  // reader drills into its state (as the meeting maps do, #2420).
  const scale = surveyRange(data.areas)
  const missing = feats.some((f) => byFips.get(f.id)?.value_pct == null)
  const stateOnly = level === 'state' && stateCode != null
  const viewBox = useMemo(() => {
    if (!stateCode || feats.length === 0) return NATIONAL_BBOX
    return fitFrame(bboxOf(feats), AR, 0.06)
  }, [stateCode, feats])
  const featName = (id: string) => feats.find((f) => f.id === id)?.name ?? ''
  const shownArea = active ? byFips.get(active) ?? null : null
  const readout = active ? areaReadout(shownArea, featName(active) || stateName || 'This area', level === 'county' ? active : undefined) : 'Hover or tap an area for its value.'
  const pickCode = !stateCode && active ? STATE_FIPS_TO_CODE[active.slice(0, 2)] ?? null : null
  const title = (
    <>
      {surveyTitle(m, inScope, stateName)}
      <HowCalculated caption={{ method: '', basis: surveyHowText(m) }} link={{ href: m.source_url, label: `${m.publisher}: source and data` }} />
    </>
  )
  const hit = (e: { target: EventTarget }) => (e.target as Element).getAttribute?.('data-fips') ?? null
  return (
    <figure className="stance-map stance-map--survey" data-layer="survey" aria-labelledby={labelledBy}>
      <p className="m-0 mb-1 text-xs text-stone-600" data-testid="survey-scope-label">{surveyScopeLabel(m, stateName)}</p>
      <ChartFrame
        title={title}
        legend={surveyLegend(m, scale, missing || inScope.length === 0)}
        controls={controls}
        source={<span data-survey-credit="">{m.publisher}, {m.survey_name}{formatPeriod(m.period_start, m.period_end) ? ` · data from ${formatPeriod(m.period_start, m.period_end)}` : ''}</span>}
      >
        <p className="m-0 mb-1 min-h-[1.25rem] text-xs text-stone-800" aria-live="polite" data-testid="survey-readout">
          {readout}
          {shownArea?.poll_url && (
            <a className="ml-2 underline" href={shownArea.poll_url} target="_blank" rel="noopener noreferrer" data-testid="survey-poll-link">
              {shownArea.pollster ? `${shownArea.pollster}: the poll` : 'The poll'}
            </a>
          )}
          {pickCode && onPickState && (
            <button type="button" className="ml-2 underline" data-testid="survey-open-state" onClick={() => onPickState(pickCode)}>
              Open {STATE_CODE_TO_NAME[pickCode] ?? pickCode}
            </button>
          )}
        </p>
        <svg
          viewBox={viewBox.join(' ')}
          className="block h-auto w-full"
          style={stateCode ? { maxHeight: 'min(60vh, 520px)' } : undefined}
          role="img"
          aria-label={surveyTitle(m, inScope, stateName)}
          data-survey-map={stateCode ? 'state' : 'national'}
          onMouseMove={(e) => setActive(hit(e) ?? null)}
          onMouseLeave={() => setActive(null)}
          onClick={(e) => setActive(hit(e) ?? null)}
        >
          {feats.map((f) => {
            const a = byFips.get(f.id)
            return (
              <path
                key={f.id}
                d={path(f)}
                data-fips={f.id}
                fill={surveyFill(a?.value_pct, scale?.min ?? 0, scale?.max ?? 0, surveyRampFor(m))}
                stroke={active === f.id ? '#0f172a' : '#ffffff'}
                strokeWidth={active === f.id ? 1.4 : level === 'county' && !stateCode ? 0.25 : 0.6}
                strokeLinejoin="round"
              />
            )
          })}
        </svg>
      </ChartFrame>
      {stateOnly && <p className="stance-note" data-survey-note="">This survey isn’t reported by county.</p>}
      {!stateOnly && inScope.length === 0 && (
        <p className="stance-note" data-survey-note="">No survey estimates for {stateName ?? 'this area'}.</p>
      )}
    </figure>
  )
}

/**
 * The Survey option's map (#3112), drawn where a topic's meeting map would be: every US county nationally for a county-level
 * survey (the finest level its source publishes), that state's counties when drilled; states for a state-level survey, where
 * a drilled state keeps its one shade and says the survey isn't reported by county. One layer, so no locations switch.
 */
export default function SurveyMap({ data, stateCode, controls, labelledBy, onPickState }: { data: TopicSurveyMap; stateCode: string | null; controls?: ReactNode; labelledBy?: string; onPickState?: ((code: string) => void) | null }) {
  const level = data.measure?.area_level ?? 'state'
  const topo = useQuery(level === 'county' ? countiesTopo : statesTopo)
  const feats = useMemo<Feat[]>(() => {
    if (!topo.data) return []
    const all = level === 'county' ? toFeats(topo.data, 'counties') : toFeats(topo.data, 'states')
    // The fifty states and DC, as the other topic maps draw.
    const states = all.filter((f) => f.id.slice(0, 2) < '57' && !f.id.startsWith('72'))
    if (!stateCode) return states
    const fips = FIPS_OF_CODE[stateCode]
    return fips ? states.filter((f) => f.id.startsWith(fips)) : []
  }, [topo.data, level, stateCode])
  if (!data.measure) return null
  if (topo.isError) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} error onRetry={() => void topo.refetch()} />
  if (!topo.data) return <MapSkeleton aspect={NATIONAL_MAP_ASPECT} />
  return <SurveyMapFrame data={data} stateCode={stateCode} feats={feats} controls={controls} labelledBy={labelledBy} onPickState={onPickState} />
}
