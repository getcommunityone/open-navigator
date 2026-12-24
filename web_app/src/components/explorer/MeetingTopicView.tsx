import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../api/topics'
import { fetchQuestionReadings, type ReadQuote } from '../../api/questionReadings'
import api from '../../lib/api'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO } from '../../lib/dotMatrix'
import CensusDrilldownStage, { type StageHoverInfo } from '../CensusDrilldownStage'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import QuoteCard from '../stance/QuoteCard'
import { InfoHelpTrigger } from '../InfoHelpTrigger'
import { useMapDrill } from '../../hooks/useMapDrill'
import { colorFromT } from '../../utils/censusMapTransforms'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { MEASURES, cameUpShare, parseMeasure, pct, readShare, type MeasureId, type Share } from '../../utils/meetingMeasures'
import type { MeetingTopic } from '../../utils/meetingTopics'
import MeetingFigures from './MeetingFigures'
import MeetingTrend from './MeetingTrend'
import ExplorerMapLayout, { RegionDetails } from './ExplorerMapLayout'

interface PeriodCompare {
  from_year: string
  to_year: string
  rows: { key: string; earlier_share: number; later_share: number }[]
}

const fetchTopo = async (url: string) => (await fetch(url)).json()
const stale = 10 * 60_000
const noop = () => {}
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
  const compare = useQuery({
    queryKey: ['meeting-topic-period-compare', topic.slug],
    queryFn: async () => (await api.get<PeriodCompare>(`/topics/${topic.slug}/period-compare`)).data,
    staleTime: stale,
    retry: 1,
  })
  const statesTopo = useQuery({ queryKey: ['us-atlas-states-albers'], queryFn: () => fetchTopo(STATES_ALBERS_TOPO), staleTime: Infinity })
  const countiesTopo = useQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: Infinity, enabled: Boolean(mapState) })

  const meta = MEASURES[measure]
  const place = mapState ? STATE_CODE_TO_NAME[mapState] ?? mapState : 'United States'
  // "Came up" needs each place's recorded meetings, which we hold by state only.
  const noShare = measure === 'came_up' && Boolean(mapState)

  /** The shares, keyed by the map's ids: state FIPS nationally, county GEOID in a state. */
  const { shares, names, quotes } = useMemo(() => {
    const shares: Record<string, Share | null> = {}
    const names: Record<string, string> = {}
    const quotes: Record<string, ReadQuote[]> = {}
    for (const a of data?.areas ?? []) {
      const id = mapState ? a.area_id : CODE_TO_FIPS[a.area_id]
      if (!id) continue
      names[id] = a.name ?? a.area_id
      quotes[id] = a.quotes ?? []
      shares[id] = measure === 'came_up' ? null : readShare(a, measure)
    }
    if (measure === 'came_up' && !mapState) {
      for (const s of states.data?.states ?? []) {
        const id = CODE_TO_FIPS[s.state_code]
        if (!id) continue
        names[id] = s.state ?? s.state_code
        shares[id] = cameUpShare(s.meetings, s.recorded_meetings)
      }
    }
    return { shares, names, quotes }
  }, [data, states.data, measure, mapState])

  const values = Object.values(shares).flatMap((s) => (s ? [s.value] : []))
  const extent = values.length ? { min: Math.min(...values), max: Math.max(...values) } : NO_EXTENT
  // A single comparable value still needs a range to be coloured.
  const range = extent.max > extent.min ? extent : { min: 0, max: extent.max || 1 }
  const display = Object.fromEntries(Object.entries(shares).map(([id, s]) => [id, s?.value ?? null]))
  const top = Object.entries(shares)
    .flatMap(([id, s]) => (s ? [{ id, ...s }] : []))
    .sort((a, b) => b.value - a.value)[0]

  const title = top
    ? `${meta.label}: highest in ${names[top.id]}, ${pct(top.value)} of ${meta.of}`
    : `${meta.label}: ${topic.label.toLowerCase()} in ${place}`
  const legend: LegendItem[] = [
    {
      key: 'ramp',
      label: values.length ? `${pct(extent.min)} to ${pct(extent.max)} of ${meta.of}` : `Share of ${meta.of}`,
      color: colorFromT(0.5),
      shape: 'ramp',
      ramp: [0, 0.25, 0.5, 0.75, 1].map((t) => colorFromT(t)),
    },
    { key: 'none', label: `Too little on record (needs ${meta.needs})`, color: colorFromT(null) },
  ]

  const hovered = hover ? shares[hover.id] : null
  const change = hover && !mapState && measure === 'came_up' ? compare.data?.rows.find((r) => r.key === STATE_FIPS_TO_CODE[hover.id]) : null
  const sided = measure === 'for' || measure === 'against' ? measure : null
  const quote = hover ? (quotes[hover.id] ?? []).find((q) => q.speaker_group === 'public' && (!sided || q.side === sided)) : undefined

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
  const map =
    reads.isError || statesTopo.isError ? (
      <p className="p-4 text-sm text-slate-600">The map could not be loaded right now.</p>
    ) : noShare ? (
      <p className="p-4 text-sm text-slate-600">We can't compare counties on "came up" yet. Pick a public comment or vote figure.</p>
    ) : (
      <ChartFrame title={title} caption={`${topic.label}${data?.question_label ? `: ${data.question_label}?` : ''} · ${meta.label}, by ${mapState ? 'county' : 'state'}, all time`} legend={legend}>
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
          onHoverInfo={(info) => info && setHover(info)}
        />
      </ChartFrame>
    )

  return (
    <ExplorerMapLayout
      map={map}
      level={level}
      status={mapState ? `${place} · ${areas} counties with meetings read` : `${areas} states · click any to drill in`}
      onReset={() => {
        setHover(null)
        drill.open(null)
      }}
      aside={
        <>
          <RegionDetails
            name={hover?.name ?? null}
            level={level}
            showing={`${meta.label.toLowerCase()}, as a share of ${meta.of}`}
            help={
              <InfoHelpTrigger
                topic={meta.label}
                align="right"
                help={`Each area is coloured by ${meta.label.toLowerCase()} as a share of its ${meta.of}, from meeting records and recordings. An area needs ${meta.needs}. Our recordings don't cover every government.`}
              />
            }
          >
            {hover ? (
              <div aria-live="polite">
                <p className="mt-1 text-sm text-slate-800">
                  {hovered ? `${pct(hovered.value)} (${hovered.n.toLocaleString('en-US')} of ${hovered.of.toLocaleString('en-US')} ${meta.of})` : 'Too little on record to compare'}
                  {change && compare.data
                    ? ` · ${compare.data.from_year}: ${pct(change.earlier_share * 100)}, ${compare.data.to_year}: ${pct(change.later_share * 100)}`
                    : ''}
                </p>
                {quote ? (
                  <div className="mt-2">
                    <QuoteCard
                      key={`${quote.video_id}-${quote.start_seconds}`}
                      compact
                      speakerFirst
                      inlineVideo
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
          <MeetingFigures cameUp={facts.data?.meetings} totals={data?.totals} measure={measure} onMeasure={set} />
          <p className="text-[11px] leading-snug text-slate-600">{NEUTRAL_LINE}</p>
        </>
      }
    >
      <MeetingTrend topic={topic.slug} stateCode={mapState} place={place} />
    </ExplorerMapLayout>
  )
}
