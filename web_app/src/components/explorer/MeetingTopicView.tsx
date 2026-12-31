import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicPlaces, fetchTopicStates } from '../../api/topics'
import { fetchQuestionReadings, type ReadQuote } from '../../api/questionReadings'
import { COUNTIES_ALBERS_TOPO, STATES_ALBERS_TOPO, albersPoint, featAt, toFeats } from '../../lib/dotMatrix'
import { recordedByCounty, recordedCountyShares } from '../home/shapeMeasure'
import CensusDrilldownStage, { type StageHoverInfo } from '../CensusDrilldownStage'
import ChartFrame, { Swatch } from '../chart/ChartFrame'
import { ChoroplethLegend } from '../CensusMapLegends'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import QuoteCard from '../stance/QuoteCard'
import { InfoHelpTrigger } from '../InfoHelpTrigger'
import { prefersStillMedia } from '../../utils/touchOnly'
import { useMapCounty, useMapDrill } from '../../hooks/useMapDrill'
import { useReaderPlace } from '../../hooks/useMyTowns'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { countiesNoun, countyTitle } from '../../utils/countyNames'
import { countyStatus } from '../../utils/countyStatus'
import { MAP_COUNTY_PARAM, withMapCounty } from '../../utils/mapDrill'
import { rankedPlaces } from '../../utils/rankedPlaces'
import { OPEN_COUNTY_EDGE } from '../../utils/censusMapTransforms'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { MEASURES, MIN_RECORDED, MIN_TOPIC, cameUpShare, parseMeasure, pct, readShare, type MeasureId, type Share } from '../../utils/meetingMeasures'
import { meetingCountyTitle, meetingMapTitle } from '../../utils/meetingMapTitle'
import type { MeetingTopic } from '../../utils/meetingTopics'
import LoadError from '../loading/LoadError'
import InlineSkeleton from '../loading/InlineSkeleton'
import MeetingFigures from './MeetingFigures'
import TopPlaces from './TopPlaces'
import MeetingTrend, { useMeetingYears } from './MeetingTrend'
import KpiSparkline from '../KpiSparkline'
import AreaPanel, { type AreaReading } from './AreaPanel'
import ExplorerMapLayout from './ExplorerMapLayout'
import OwnTownCard from './OwnTownCard'
import MeetingsBehindMap, { type CountyGovernments } from './MeetingsBehindMap'
import RankedPlaces from './RankedPlaces'

const fetchTopo = async (url: string) => (await fetch(url)).json()
const stale = 10 * 60_000
const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
const NO_EXTENT = { min: 0, max: 1 }
const PUERTO_RICO = '72'
const CODE_TO_FIPS = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))

/** A place's name inside a sentence. */
const inWords = (name: string) => (name === 'District of Columbia' ? 'the District of Columbia' : name)

/** The place of `share` among them all, highest first; none for an area too thin to compare. */
const rankIn = (share: Share | null | undefined, all: (Share | null)[]) => (share ? all.filter((s) => s && s.value > share.value).length + 1 : null)

/**
 * The explorer's meeting map (#5286): a gradient map of one measure, the meetings behind it, its trend by year, and the
 * recording on hover. The open area (country, state or county) is in the address, and the title, the pickers, the panel and
 * the lists all speak for it; pointing at another area shows that one's figures apart (#5597).
 */
export default function MeetingTopicView({ topic }: { topic: MeetingTopic }) {
  const [sp, setSp] = useSearchParams()
  const drill = useMapDrill()
  const mapState = drill.state
  const { county: askedCounty, open: openCounty } = useMapCounty(mapState)
  const mapRef = useRef<HTMLDivElement>(null)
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
  const { countyShares, governments } = useMemo(() => {
    if (!mapState || !countiesTopo.data) return { countyShares: null, governments: null }
    const fips = CODE_TO_FIPS[mapState]
    const feats = toFeats(countiesTopo.data, 'counties').filter((f) => fips && f.id.startsWith(fips))
    const on = [places.data?.recorded_places, new Set(feats.map((f) => f.id)), albersPoint, (x: number, y: number) => featAt(x, y, feats)?.id ?? null] as const
    return { countyShares: recordedCountyShares(...on), governments: recordedByCounty(...on) }
  }, [mapState, countiesTopo.data, places.data])

  /** Every county the map draws in this state, by name, for the picker. */
  const countyOptions = useMemo(
    () =>
      Object.entries(countyNames)
        .flatMap(([value, name]) => (mapState && name && STATE_FIPS_TO_CODE[value.slice(0, 2)] === mapState ? [{ value, label: countyTitle(name, value) }] : []))
        .sort((a, b) => a.label.localeCompare(b.label)),
    [countyNames, mapState],
  )
  // An address naming a county this state doesn't have shows the state, and the code leaves the address (#4254).
  const countyInAddress = sp.get(MAP_COUNTY_PARAM)
  const unknownCounty = countyInAddress != null && (!askedCounty || (countiesTopo.data != null && !countyNames[askedCounty]))
  useEffect(() => {
    if (unknownCounty) setSp((prev) => withMapCounty(prev, null), { replace: true, preventScrollReset: true })
  }, [unknownCounty, setSp])
  const county = unknownCounty ? null : askedCounty
  const countyName = county ? (countyNames[county] ? countyTitle(countyNames[county]!, county) : 'One county') : null
  // The reader's own county, on their own state's map while no county is open (#5858). Never put in the address.
  const { place: home } = useReaderPlace()
  const ownCounty = !county && home?.county && home.state === mapState ? countyOptions.find((c) => c.label.toLowerCase() === home.county.toLowerCase()) ?? null : null
  /** The open area, as the title, the panel and the lists name it. */
  const area = countyName ? `${countyName}, ${place}` : mapState ? inWords(place) : 'the United States'
  /** The open county's governments: the map's figure is added up from these ids. */
  const countyGovernments = useMemo<CountyGovernments | null>(() => {
    if (!county || !governments) return null
    const ids = (governments.get(county) ?? []).map((g) => g.jurisdiction_id)
    const nameOf = (p: { jurisdiction_name: string | null }) => (p.jurisdiction_name ?? '').toLowerCase()
    const all = places.data?.by_place ?? []
    const names = all.filter((p) => ids.includes(p.jurisdiction_id) && nameOf(p) && all.filter((q) => nameOf(q) === nameOf(p)).length === 1).map(nameOf)
    return { ids, names: new Set(names) }
  }, [county, governments, places.data])

  /** The shares, keyed by the map's ids: state FIPS nationally, county GEOID in a state. */
  const { shares, cameUpShares, names, quotes } = useMemo(() => {
    const shares: Record<string, Share | null> = {}
    const cameUpShares: Record<string, Share | null> = {}
    const names: Record<string, string> = {}
    const quotes: Record<string, ReadQuote[]> = {}
    for (const a of data?.areas ?? []) {
      const id = mapState ? a.area_id : CODE_TO_FIPS[a.area_id]
      if (!id) continue
      names[id] = (mapState && countyNames[id] ? countyTitle(countyNames[id]!, id) : (a.name ?? STATE_CODE_TO_NAME[a.area_id])) ?? 'one area'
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
          names[id] = countyNames[id] ? countyTitle(countyNames[id]!, id) : (names[id] ?? 'one county')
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
  const noun = mapState ? countiesNoun(CODE_TO_FIPS[mapState]) : 'states'
  // A question narrows only the public comment figures; "came up" and votes cover the whole topic.
  const asked = measure === 'for' || measure === 'against' || measure === 'both' || measure === 'none' ? data?.question_label : null
  const title = county
    ? meetingCountyTitle({ topic, question: asked, measure, share: shares[county]?.value ?? null, place: area })
    : meetingMapTitle({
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
  const caption = `${asked ? `${topic.label}. ` : ''}${capital(shadeMeta.what)}, as a share of ${shadeMeta.of}, by ${mapState ? `county in ${inWords(place)}` : 'state'}, all time.${zeroSides ? ' No place has the side picked, so the shades show this instead.' : ''}`
  const legend = (
    <>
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
      {county ? (
        <p className="m-0 mt-1 flex items-center gap-1.5 text-[13px] text-slate-700">
          <Swatch item={{ key: 'open', label: countyName, color: OPEN_COUNTY_EDGE, shape: 'box' }} />
          {countyName}, the county that is open
        </p>
      ) : ownCounty ? (
        <p className="m-0 mt-1 flex items-center gap-1.5 text-[13px] text-slate-700">
          <Swatch item={{ key: 'own', label: ownCounty.label, color: OPEN_COUNTY_EDGE, shape: 'box' }} />
          {ownCounty.label}, your county
        </p>
      ) : null}
    </>
  )

  const sided = measure === 'for' || measure === 'against' ? measure : null
  const quoteFor = (id: string) => (quotes[id] ?? []).find((q) => q.speaker_group === 'public' && (!sided || q.side === sided))
  // Pointing at the open county adds nothing: the panel already shows it.
  const pointed = hover && hover.id !== county ? hover : null

  // The pointed-at state's own trend; counties have no yearly figures.
  const hoverState = pointed && !mapState ? STATE_FIPS_TO_CODE[pointed.id] ?? null : null
  const { years, isLoading: yearsLoading, isError: yearsError } = useMeetingYears(topic.slug, hoverState, Boolean(hoverState))
  const readArea = (id: string) => data?.areas?.find((a) => (mapState ? a.area_id : CODE_TO_FIPS[a.area_id]) === id)
  const stateCounts = states.data?.states.find((s) => s.state_code === mapState)
  const nationShares = (states.data?.states ?? []).map((s) => cameUpShare(s.meetings, s.recorded_meetings))
  /** The meetings behind an area's "came up", as plain counts. */
  const countsOf = (id: string) => {
    if (mapState) {
      const c = countyShares?.get(id)
      return countyShares ? { n: c?.topic ?? 0, of: c?.recorded ?? 0 } : null
    }
    const s = states.data?.states.find((x) => CODE_TO_FIPS[x.state_code] === id)
    return s?.recorded_meetings != null ? { n: s.meetings, of: s.recorded_meetings } : null
  }
  const readingOf = (id: string): AreaReading => ({
    share: shares[id] ?? null,
    rank: zeroSides ? null : rankIn(shares[id], Object.values(shares)),
    among: values.length,
    noun,
    counted: measure === 'came_up' ? countsOf(id) : null,
  })
  /** The open area's own figure. A state's rank is among the states, and only "came up" has every state to rank it with. */
  const stateShare = !mapState ? null : measure === 'came_up' ? (stateCounts ? cameUpShare(stateCounts.meetings, stateCounts.recorded_meetings) : null) : data?.totals ? readShare(data.totals, measure) : null
  const figureFrom = [reads, ...(measure !== 'came_up' ? [] : county ? [places, countiesTopo] : [states])]
  const openReading: AreaReading | 'loading' | null = !mapState || figureFrom.some((q) => q.isError)
    ? null
    : figureFrom.some((q) => q.isPending)
      ? 'loading'
      : county
        ? readingOf(county)
        : { share: stateShare, rank: measure === 'came_up' ? rankIn(stateShare, nationShares) : null, among: nationShares.filter(Boolean).length, noun: 'states' }
  // The figures below are the open area's, so they are the ones the list under the map repeats.
  const cameUp = county ? (countyShares ? (countyShares.get(county)?.topic ?? 0) : null) : facts.data?.meetings
  const recorded = county ? (countyShares?.get(county)?.recorded ?? 0) : 0
  const pointedRead = pointed ? readArea(pointed.id) : undefined

  const openOwn = () => {
    setHover(null)
    openCounty(ownCounty!.value)
  }
  const ownCount = ownCounty && countyShares ? (countyShares.get(ownCounty.value) ?? { topic: 0, recorded: 0 }) : null
  const ownStatus = ownCounty ? (
    <>
      <button type="button" onClick={openOwn} className="-my-3 inline-block py-3 font-semibold leading-snug text-teal-200 underline underline-offset-2 hover:text-white">
        {ownCounty.label}
      </button>
      {ownCount ? (ownCount.recorded ? `: came up in ${ownCount.topic.toLocaleString('en-US')} of ${ownCount.recorded.toLocaleString('en-US')} recorded ${ownCount.recorded === 1 ? 'meeting' : 'meetings'}` : ': we hold no recorded meetings here') : null}
    </>
  ) : null

  const quoteCard = (id: string, name: string, inlineVideo: 'click' | 'autoplay') => {
    const quote = quoteFor(id)
    return quote ? (
      <div className="mt-2">
        <QuoteCard
          key={`${quote.video_id}-${quote.start_seconds}`}
          compact
          speakerFirst
          inlineVideo={inlineVideo}
          place={quote.jurisdiction_name ?? name}
          date={null}
          quote={quote.quote}
          side={quote.side}
          speakerName={quote.speaker_display ?? null}
          videoId={quote.video_id}
          startSeconds={quote.start_seconds ?? null}
          url={quote.video_url ?? null}
        />
      </div>
    ) : null
  }

  /** The areas in order, by the same shares the map is coloured with. Other measures have no such list: areas are ordered
   *  only by a share of recorded meetings. */
  const byCameUp = measure === 'came_up' || zeroSides
  const ranked = byCameUp ? rankedPlaces(display, (id) => names[id], 'higher') : []
  const drawn = mapState ? countyOptions.map((c) => c.value) : (statesTopo.data?.objects?.states?.geometries ?? []).map((g: { id?: string | number }) => String(g.id).padStart(2, '0'))
  const leftOut = drawn.filter((id: string) => !ranked.some((p) => p.id === id)).length
  const mentioned = topic.mentioned ?? topic.subject
  const leftOutLine = leftOut
    ? `${leftOut.toLocaleString('en-US')} of ${drawn.length.toLocaleString('en-US')} ${noun} left out: fewer than ${MIN_RECORDED} recorded meetings, or fewer than ${MIN_TOPIC} that mentioned ${mentioned}.`
    : undefined
  /** Opens an area from the list, then shows it: the map moves under the reader's eyes and the keyboard's focus. */
  const openFromList = (id: string) => {
    setHover(null)
    if (mapState) openCounty(id)
    else drill.open(STATE_FIPS_TO_CODE[id] ?? null)
    mapRef.current?.focus({ preventScroll: true })
    mapRef.current?.scrollIntoView({ block: 'nearest' })
  }

  const set = (m: MeasureId) =>
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        n.set('show', m)
        return n
      },
      { replace: true, preventScrollReset: true },
    )

  const areas = Object.keys(shares).length
  const needsStates = (measure === 'came_up' || zeroSides) && !mapState
  const needsPlaces = (measure === 'came_up' || zeroSides) && Boolean(mapState)
  const needsLoading = (needsStates && states.isPending) || (needsPlaces && (places.isPending || countiesTopo.isPending))
  const map = (bar: ReactNode) =>
    reads.isError || statesTopo.isError || (needsStates && states.isError) || (needsPlaces && places.isError) ? (
      <LoadError what="the map" />
    ) : reads.isPending || statesTopo.isPending || needsLoading ? (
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
          pinnedCountyGeoid={county ?? ownCounty?.value ?? null}
          countyNameById={names}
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
          onPickCounty={({ geoid }) => {
            setHover(null)
            openCounty(geoid)
          }}
          // One step out: from a county to its state, from a state to the country.
          onResetToNation={() => (county ? openCounty(null) : drill.open(null))}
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
      mapRef={mapRef}
      level={ownCounty ? 'Your county' : undefined}
      county={
        mapState
          ? {
              value: county ?? '',
              options: countyOptions,
              onPick: (geoid) => {
                setHover(null)
                openCounty(geoid)
              },
            }
          : undefined
      }
      status={
        county
          ? cameUp == null
            ? countyName!
            : recorded
              ? `${countyName}: came up in ${cameUp.toLocaleString('en-US')} of ${recorded.toLocaleString('en-US')} recorded ${recorded === 1 ? 'meeting' : 'meetings'}`
              : `${countyName}: we hold no recorded meetings here`
          : ownStatus ?? (mapState ? `${countyStatus(place, areas, measure)}. Pick one to open it.` : 'Pick any state to open it.')
      }
      // An open county is the reader's question, so the town's card makes room for it.
      first={county ? null : <OwnTownCard state={mapState} />}
      aside={
        <>
          <AreaPanel
            place={countyName ? area : place}
            reading={openReading}
            label={meta.label}
            of={meta.of}
            help={<InfoHelpTrigger topic={meta.label} align="right" help={help} />}
            hint={mapState ? 'Point at a county to see its figure. Pick it to open it.' : 'Point at a state to see its figure. Pick it to open it.'}
            pointed={
              pointed
                ? {
                    name: names[pointed.id] ?? pointed.name,
                    reading: readingOf(pointed.id),
                    onClose: () => setHover(null),
                    details: (
                      <>
                        {pointedRead?.meetings_read ? (
                          <p className="m-0 mt-1 text-[13px] leading-snug text-slate-600">
                            In the {pointedRead.meetings_read.toLocaleString('en-US')} {pointedRead.meetings_read === 1 ? 'meeting' : 'meetings'} we’ve read there, the public spoke for it in {pointedRead.public_for.toLocaleString('en-US')}, against it in{' '}
                            {pointedRead.public_against.toLocaleString('en-US')} and both ways in {pointedRead.public_both.toLocaleString('en-US')}.
                          </p>
                        ) : null}
                        {hoverState ? (
                          <div className="mt-2" data-testid="meeting-hover-trend">
                            {years.length > 1 ? (
                              <>
                                <KpiSparkline points={years.map((y) => ({ x: Number(y.year), y: y.share }))} width={240} height={44} />
                                <p className="m-0 text-[13px] leading-snug text-slate-600">
                                  Came up in {pct(years[0]!.share * 100)} of recorded meetings in {years[0]!.year}, {pct(years[years.length - 1]!.share * 100)} in {years[years.length - 1]!.year}
                                </p>
                              </>
                            ) : (
                              <p className="m-0 text-[13px] text-slate-600">{yearsError ? 'The trend could not be loaded right now.' : yearsLoading ? 'Loading the trend…' : 'Not enough years on record to show a trend.'}</p>
                            )}
                          </div>
                        ) : null}
                        {quoteCard(pointed.id, pointed.name, prefersStillMedia() ? 'click' : 'autoplay')}
                      </>
                    ),
                  }
                : null
            }
          >
            {county ? quoteCard(county, area, 'click') : null}
          </AreaPanel>
          <MeetingFigures subject={topic.label.toLowerCase()} where={area} cameUp={cameUp} totals={county ? readArea(county) ?? null : data?.totals} measure={measure} onMeasure={set} />
          {ranked.length ? (
            <RankedPlaces
              // A new list starts closed: the open one's "Show all" belongs to another state.
              key={mapState ?? 'US'}
              title={mapState ? `${place} ${noun}, highest first` : 'States, highest first'}
              barLabel="Share of recorded meetings where it came up"
              places={ranked}
              format={pct}
              onPick={openFromList}
              canOpen={(id) => id !== PUERTO_RICO}
              current={county}
              noun={noun}
              source={leftOutLine}
            />
          ) : byCameUp && leftOutLine && !needsLoading ? (
            <p className="m-0 rounded-xl border border-slate-200 bg-white p-4 text-[13px] leading-snug text-slate-700">{leftOutLine}</p>
          ) : !byCameUp ? (
            <p className="m-0 rounded-xl border border-slate-200 bg-white p-4 text-[13px] leading-snug text-slate-700">Pick “mentioned it” to list the {noun} in order. They are ordered only by how often the topic came up.</p>
          ) : null}
          <TopPlaces topic={topic} stateCode={mapState} county={county && countyGovernments ? { name: countyName!, ids: new Set(countyGovernments.ids) } : null} />
          <p className="text-[13px] leading-snug text-slate-600">{NEUTRAL_LINE}</p>
        </>
      }
      after={<MeetingTrend topic={topic.slug} stateCode={mapState} place={place} note={county ? `All of ${place}: counties have no yearly figures.` : undefined} />}
    >
      <MeetingsBehindMap
        topic={topic}
        topicId={data?.topic_id}
        state={mapState}
        place={area}
        county={countyGovernments}
        panelCount={cameUp}
        ready={!county || countyGovernments != null}
        failed={Boolean(county) && (reads.isError || places.isError || countiesTopo.isError)}
      />
    </ExplorerMapLayout>
  )
}
