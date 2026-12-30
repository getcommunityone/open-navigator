import { useMemo, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicPlaces, fetchTopicStates } from '../../api/topics'
import { fetchQuestionReadings, type ReadQuote } from '../../api/questionReadings'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO, albersPoint, featAt, toFeats } from '../../lib/dotMatrix'
import { recordedCountyShares } from '../home/shapeMeasure'
import CensusDrilldownStage, { type StageHoverInfo } from '../CensusDrilldownStage'
import ChartFrame from '../chart/ChartFrame'
import { ChoroplethLegend } from '../CensusMapLegends'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import QuoteCard from '../stance/QuoteCard'
import { InfoHelpTrigger } from '../InfoHelpTrigger'
import { prefersStillMedia } from '../../utils/touchOnly'
import { useMapDrill } from '../../hooks/useMapDrill'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { countyStatus } from '../../utils/countyStatus'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { MEASURES, cameUpShare, parseMeasure, pct, readShare, type MeasureId, type Share } from '../../utils/meetingMeasures'
import { meetingMapTitle } from '../../utils/meetingMapTitle'
import type { MeetingTopic } from '../../utils/meetingTopics'
import LoadError from '../loading/LoadError'
import InlineSkeleton from '../loading/InlineSkeleton'
import MeetingFigures from './MeetingFigures'
import TopPlaces from './TopPlaces'
import MeetingTrend, { useMeetingYears } from './MeetingTrend'
import KpiSparkline from '../KpiSparkline'
import ExplorerMapLayout, { RegionDetails } from './ExplorerMapLayout'

const fetchTopo = async (url: string) => (await fetch(url)).json()
const stale = 10 * 60_000
const noop = () => {}
const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const NO_EXTENT = { min: 0, max: 1 }
const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))

/** The explorer's meeting map (#5286): a gradient map of one measure, its trend by year, and the recording on hover. */
export default function MeetingTopicView({ topic }: { topic: MeetingTopic }) {
  const [sp, setSp] = useSearchParams()
  const drill = useMapDrill()
  const mapState = drill.state
  const question = sp.get('proposition')
  const measure = parseMeasure(sp.get('show'))
  const [hover, setHover] = useState<StageHoverInfo | null>(null)
  const phone = useMediaQuery('(max-width: 640px)')

  const reads = useQuery({
    queryKey: ['meeting-topic-reads', topic.slug, mapState ?? '', question ?? ''],
    queryFn: () => fetchQuestionReadings(topic.slug, { state: mapState, question, window: 'all' }),
    staleTime: stale,
    retry: 1,
  })
  const data = reads.data
  const states = useQuery({
    queryKey: ['topic-story', data?.topic_id, 'states', 0],
    queryFn: () => fetchTopicStates(data!.topic_id as number, { quotes_per_state: 0 }),
    enabled: data?.topic_id != null,
    staleTime: stale,
    retry: 1,
  })
  const facts = useQuery({
    queryKey: ['meeting-topic-facts', topic.slug, mapState ?? ''],
    queryFn: () => fetchTopicCaptionFacts(topic.slug, mapState ?? undefined),
    staleTime: stale,
    retry: 1,
  })
  const statesTopo = useQuery({ queryKey: ['us-atlas-states-albers'], queryFn: () => fetchTopo(STATES_ALBERS_TOPO), staleTime: Infinity })
  const countiesTopo = useQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: Infinity, enabled: Boolean(mapState) })

  const countyNames = useMemo(
    () => Object.fromEntries((countiesTopo.data?.objects?.counties?.geometries ?? []).map((g: { id?: string | number; properties?: { name?: string } }) => [String(g.id), g.properties?.name])) as Record<string, string | undefined>,
    [countiesTopo.data],
  )
  const meta = MEASURES[measure]
  const place = mapState ? STATE_CODE_TO_NAME[mapState] ?? mapState : 'United States'
  // A county's "came up" share is the one the home map shows: its governments' topic and recorded meetings (#5103).
  const places = useQuery({
    queryKey: ['topic-story', data?.topic_id, 'places', mapState, 'public', ''],
    queryFn: () => fetchTopicPlaces(data!.topic_id as number, mapState!),
    enabled: Boolean(mapState) && data?.topic_id != null,
    staleTime: stale,
    retry: 1,
  })
  const countyShares = useMemo(() => {
    if (!mapState || !countiesTopo.data) return null
    const fips = CODE_TO_FIPS[mapState]
    const feats = toFeats(countiesTopo.data, 'counties').filter((f) => fips && f.id.startsWith(fips))
    return recordedCountyShares(places.data?.recorded_places, new Set(feats.map((f) => f.id)), albersPoint, (x, y) => featAt(x, y, feats)?.id ?? null)
  }, [mapState, countiesTopo.data, places.data])

  /** The shares, keyed by the map's ids: state FIPS nationally, county GEOID in a state. */
  const { shares, cameUpShares, names, quotes } = useMemo(() => {
    const shares: Record<string, Share | null> = {}
    const cameUpShares: Record<string, Share | null> = {}
    const names: Record<string, string> = {}
    const quotes: Record<string, ReadQuote[]> = {}
    for (const a of data?.areas ?? []) {
      const id = mapState ? a.area_id : CODE_TO_FIPS[a.area_id]
      if (!id) continue
      names[id] = a.name ?? (mapState ? countyNames[id] && `${countyNames[id]} County` : STATE_CODE_TO_NAME[a.area_id]) ?? 'one area'
      quotes[id] = a.quotes ?? []
      shares[id] = measure === 'came_up' ? null : readShare(a, measure)
    }
    if (!mapState) {
      for (const s of states.data?.states ?? []) {
        const id = CODE_TO_FIPS[s.state_code]
        if (!id) continue
        if (!names[id]) names[id] = s.state ?? s.state_code
        cameUpShares[id] = cameUpShare(s.meetings, s.recorded_meetings)
        if (measure === 'came_up') shares[id] = cameUpShares[id]
      }
    } else {
      for (const [id, a] of countyShares ?? []) {
        if (measure === 'came_up' || !names[id]) {
          names[id] = countyNames[id] ? `${countyNames[id]} County` : (names[id] ?? 'one county')
        }
        cameUpShares[id] = a.case === 'share' && a.share != null && a.recorded != null ? { value: a.share * 100, n: a.topic, of: a.recorded } : null
        if (measure === 'came_up') shares[id] = cameUpShares[id]
      }
    }
    return { shares, cameUpShares, names, quotes }
  }, [data, states.data, measure, mapState, countyNames, countyShares])

  const isSide = measure === 'for' || measure === 'against' || measure === 'both'
  const values = Object.values(shares).flatMap((s) => (s ? [s.value] : []))
  // When no public speaker took the selected side in any qualifying area, shade by came-up share instead of a flat 0% map (#5383).
  const zeroSides = isSide && values.length > 0 && values.every((v) => v === 0)
  const mapShares = zeroSides ? cameUpShares : shares
  const mapValues = Object.values(mapShares).flatMap((s) => (s ? [s.value] : []))
  const mapExtent = mapValues.length ? { min: Math.min(...mapValues), max: Math.max(...mapValues) } : NO_EXTENT
  // A single comparable value still needs a range to be coloured.
  const range = mapExtent.max > mapExtent.min ? mapExtent : { min: 0, max: mapExtent.max || 1 }
  const display = Object.fromEntries(Object.entries(mapShares).map(([id, s]) => [id, s?.value ?? null]))
  const top = Object.entries(shares)
    .flatMap(([id, s]) => (s ? [{ id, ...s }] : []))
    .sort((a, b) => b.value - a.value)[0]

  const tied = top ? values.filter((v) => v === top.value).length : 0
  // A question narrows only the public comment figures; "came up" and votes cover the whole topic.
  const asked = measure === 'for' || measure === 'against' || measure === 'both' || measure === 'none' ? data?.question_label : null
  const title = meetingMapTitle({
    topic,
    question: asked,
    measure,
    top: top ? { name: names[top.id] ?? 'one place', value: top.value } : null,
    tied,
    among: mapState ? 'counties' : 'states',
    place: mapState ? place : 'the United States',
    nobody: zeroSides,
  })
  const shadeMeta = zeroSides ? MEASURES.came_up : meta
  const help = `Each area is coloured by ${shadeMeta.what}, as a share of its ${shadeMeta.of}, from meeting records and recordings. An area needs ${shadeMeta.needs}. Our recordings don't cover every government.`
  // The share behind the shades, in words, under a title that says only the takeaway (#5631).
  const caption = `${asked ? `${topic.label}. ` : ''}${capital(shadeMeta.what)}, as a share of ${shadeMeta.of}, by ${mapState ? 'county' : 'state'}, all time.${zeroSides ? ' No place has the side picked, so the shades show this instead.' : ''}`
  const legend = (
    <ChoroplethLegend
      min={range.min}
      max={range.max}
      scale="linear"
      format={pct}
      among={mapState ? 'counties' : 'states'}
      values={phone ? 3 : 5}
      figures={mapValues}
      direction={`Darker is a larger share of ${shadeMeta.of}.`}
      unit={`of ${shadeMeta.of}`}
      none="Too little on record"
      metricHelp={help}
    />
  )

  const hovered = hover ? shares[hover.id] : null
  const sided = measure === 'for' || measure === 'against' ? measure : null
  const quote = hover ? (quotes[hover.id] ?? []).find((q) => q.speaker_group === 'public' && (!sided || q.side === sided)) : undefined

  // The pointed-at state's own trend; counties have no yearly figures.
  const hoverState = hover && !mapState ? STATE_FIPS_TO_CODE[hover.id] ?? null : null
  const { years, isLoading: yearsLoading, isError: yearsError } = useMeetingYears(topic.slug, hoverState, Boolean(hoverState))
  // The panel reads for the state or county pointed at, else for the map's own scope.
  const pointedArea = hover ? data?.areas?.find((a) => (mapState ? a.area_id : CODE_TO_FIPS[a.area_id]) === hover.id) : undefined
  const scopeState = hoverState ?? mapState
  const cameUp = !hover ? facts.data?.meetings : mapState ? (countyShares?.get(hover.id)?.topic ?? null) : states.data?.states.find((s) => s.state_code === hoverState)?.meetings
  const rank = hovered ? Object.values(shares).filter((s) => s && s.value > hovered.value).length + 1 : null

  const set = (m: MeasureId) =>
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        n.set('show', m)
        return n
      },
      { replace: true, preventScrollReset: true },
    )

  const level = mapState ? 'state' : 'nation'
  const areas = Object.keys(shares).length
  const needsStates = (measure === 'came_up' || zeroSides) && !mapState
  const needsPlaces = (measure === 'came_up' || zeroSides) && Boolean(mapState)
  const map = (bar: ReactNode) =>
    reads.isError || statesTopo.isError || (needsStates && states.isError) || (needsPlaces && places.isError) ? (
      <LoadError what="the map" />
    ) : reads.isPending || statesTopo.isPending || (needsStates && states.isPending) || (needsPlaces && (places.isPending || countiesTopo.isPending)) ? (
      <p className="p-4 text-sm">
        <InlineSkeleton width="30ch" />
      </p>
    ) : (
      <ChartFrame titleAs="h2" titleClassName="!font-sans !text-[17px]" legendClassName="!mt-2" title={title} caption={caption} legend={legend}>
        <CensusDrilldownStage
          view={mapState ? 'state' : 'nation'}
          statesTopo={statesTopo.data ?? null}
          countiesTopo={countiesTopo.data ?? null}
          selectedStateFips={mapState ? CODE_TO_FIPS[mapState] ?? null : null}
          selectedCountyGeoid={null}
          stateDisplayById={mapState ? {} : display}
          countyDisplayByGeoid={mapState ? display : {}}
          stateChoroExtent={range}
          countyChoroExtent={range}
          stateBubbleExtent={NO_EXTENT}
          countyBubbleExtent={NO_EXTENT}
          scale="linear"
          viz="filled"
          onPickState={(fips) => {
            setHover(null)
            drill.open(STATE_FIPS_TO_CODE[fips] ?? null)
          }}
          onPickCounty={noop}
          onResetToNation={() => drill.open(null)}
          // The last area pointed at stays, so the reader can reach its video.
          // In a drilled state, the neighbouring states have no figures here.
          onHoverInfo={(info) => info && !(mapState && info.kind === 'state') && setHover(info)}
        />
        <div className="mt-2">{bar}</div>
      </ChartFrame>
    )

  return (
    <ExplorerMapLayout
      map={map}
      state={mapState}
      onState={(code) => {
        setHover(null)
        drill.open(code)
      }}
      status={mapState ? countyStatus(place, areas, measure) : 'Pick any state to open it.'}
      aside={
        <>
          <RegionDetails
            name={hover?.name ?? null}
            level={level}
            showing={`${meta.what}, as a share of ${meta.of}`}
            help={
              <InfoHelpTrigger
                topic={meta.label}
                align="right"
                help={help}
              />
            }
          >
            {hover ? (
              <div aria-live="polite">
                <button type="button" className="min-h-11 text-[14px] font-semibold text-teal-800 underline" onClick={() => setHover(null)}>
                  Back to {mapState ? place : 'the United States'}
                </button>
                {hovered ? (
                  <>
                    <div className="mt-1 flex items-start justify-between gap-2">
                      <span className="text-3xl font-bold tabular-nums text-slate-900">{pct(hovered.value)}</span>
                      {!zeroSides ? (
                        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                          #{rank} of {values.length}
                        </span>
                      ) : null}
                    </div>
                    <p className="text-sm font-semibold text-slate-700">{meta.label}</p>
                    <p className="text-xs text-slate-500">
                      {hovered.n.toLocaleString('en-US')} of {hovered.of.toLocaleString('en-US')} {meta.of}
                    </p>
                  </>
                ) : (
                  <p className="mt-1 text-sm text-slate-800">Too little on record to compare</p>
                )}
                {hoverState ? (
                  <div className="mt-2" data-testid="meeting-hover-trend">
                    {years.length > 1 ? (
                      <>
                        <KpiSparkline points={years.map((y) => ({ x: Number(y.year), y: y.share }))} width={240} height={44} />
                        <p className="text-[11px] leading-snug text-slate-500">
                          Came up in {pct(years[0]!.share * 100)} of recorded meetings in {years[0]!.year}, {pct(years[years.length - 1]!.share * 100)} in {years[years.length - 1]!.year}
                        </p>
                      </>
                    ) : (
                      <p className="text-[11px] text-slate-500">{yearsError ? 'The trend could not be loaded right now.' : yearsLoading ? 'Loading the trend…' : 'Not enough years on record to show a trend.'}</p>
                    )}
                  </div>
                ) : null}
                {quote ? (
                  <div className="mt-2">
                    <QuoteCard
                      key={`${quote.video_id}-${quote.start_seconds}`}
                      compact
                      speakerFirst
                      inlineVideo={prefersStillMedia() ? 'click' : 'autoplay'}
                      place={quote.jurisdiction_name ?? hover.name}
                      date={null}
                      quote={quote.quote}
                      side={quote.side}
                      speakerName={quote.speaker_display ?? null}
                      videoId={quote.video_id}
                      startSeconds={quote.start_seconds ?? null}
                      url={quote.video_url ?? null}
                    />
                  </div>
                ) : null}
              </div>
            ) : null}
          </RegionDetails>
          <TopPlaces topic={topic} stateCode={scopeState} />
          <MeetingFigures subject={topic.label.toLowerCase()} where={hover?.name ?? (mapState ? place : undefined)} cameUp={cameUp} totals={hover ? pointedArea ?? null : data?.totals} measure={measure} onMeasure={set} />
          <p className="text-[11px] leading-snug text-slate-600">{NEUTRAL_LINE}</p>
        </>
      }
    >
      <MeetingTrend topic={topic.slug} stateCode={mapState} place={place} />
    </ExplorerMapLayout>
  )
}
