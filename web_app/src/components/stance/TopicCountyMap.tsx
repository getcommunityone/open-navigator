import { useQuery } from '@tanstack/react-query'
import { colourWordsFor } from '../../utils/allQuestionsWords'
import { useSearchParams } from 'react-router-dom'
import { HEALTH_SLUG, JOBS_SLUG, SHELTERS_SLUG, layerNote, parseLayer, topicSites, type PickableLayer } from './mapLayer'
import CameraLayerFrame from './CameraLayerFrame'
import type { ReactNode } from 'react'
import { fetchTopicDivergence, fetchTopicPlaces, type TopicCompare, type TopicNeutral, type TopicSide } from '../../api/topics'
import type { TopicPositions } from '../../utils/topicPositions'
import StoryCountyMap from './StoryCountyMap'
import MapSkeleton, { useStateAspect } from './MapSkeleton'
import { keepSameMap } from '../../utils/keepSameMap'
import { useInsightYears } from '../chart/useInsightYears'
import { useInsightHeatConcern } from '../chart/useInsightHeatConcern'
import type { MapPassage } from './StoryDotMap'
import { fetchDataCenterPositions, fetchDataCenterSitePoints, fetchDataCenterUnitReadings, fetchTopicUnitReadings } from '../../api/dataCenters'
import UnitReadingNotes from './UnitReadingNotes'
import { placedUnclearComments, unitReadingPlaces, unplacedDiscussionMeetings } from './unitReadingPlaces'
import { unitReadingWords } from './unitReadingTopics'
import { fetchShelterPoints } from '../../api/shelters'
import { fetchJobResourcePoints } from '../../api/jobResources'
import { commentPlaces, mergePositionPlaces, placesHaveSides, speakerPlaces, stateSplitOf, unplacedStateSplit, v4HasSides } from './positionPlaces'
import { toJobSite, toMapSite, toShelterSite, type MapSite } from './siteMarkers'

/** The topic whose state map marks data center sites (#2212). */
const DATA_CENTERS_SLUG = 'data-centers'
/** The topic whose maps offer license plate reader camera locations (#2229). */
const CAMERAS_SLUG = 'license-plate-readers'

interface Props {
  topicId: number
  stateCode: string
  /** The town the page asked for, if any: its county stands out and its ring is drawn bold. */
  scopeCity?: string | null
  scopeLabel: string
  /** What came up ("water fluoridation"), for the map's title and captions. */
  subject: string
  /** The topic's own position words: the legend and hover lines use them where the AI read the meetings. */
  positions?: TopicPositions
  passages?: MapPassage[] | null
  cardSlot?: HTMLElement | null
  labelledBy?: string
  onPickState: (stateCode: string | null) => void
  /** A ring or a county opens the story at that town (null: the state). */
  onDrill?: (city: string | null) => void
  /**
   * A county click lists its meetings on the topic (#1925, the Data Center Story's pattern) and each town in it is a
   * button that narrows the story to that town. Used in place of `onDrill`, which opens the story straight from a click.
   */
  onTown?: (city: string) => void
  /** At the click, before the drill's zoom (#1578): warm what the next view needs. */
  onDrillStart?: (city: string | null) => void
  /** Drawn when no meeting in the state can be placed, or the place counts can't be read: the honest state outline. */
  fallback: ReactNode
  /** Forwarded to `StoryCountyMap` (#1374): home passes false to drop the side legend panel. */
  chrome?: boolean
  /** Whose position the map shows (#2016); the API default is the public's. Part of the query key, so a change refetches. */
  side?: TopicSide
  /** The Compare menu's choice (#2038); divergence also reads `/divergence` for the state's counties. */
  compare?: TopicCompare
  neutral?: TopicNeutral
  compareControl?: ReactNode
  readingNotes?: ReactNode
  /** A proposition slug from the URL (#2016); absent: the API's default (the topic's first). */
  proposition?: string
  /** The question's label (#2080), so the key names it. */
  question?: string | null
  /** The topic's slug: its meetings per year feed the map's takeaway title (#1409). */
  topicSlug?: string
}

/**
 * A topic story's state map (#1349): the state's counties with a ring for each city, town or school district where the
 * topic came up, from `GET /api/topics/{id}/places`, the same county map the Data Center Story draws. Coloured by the
 * topic's own position legend where the AI read the meetings, else grey by meetings. Meetings that can't be placed are
 * footnoted; when none can be (or the request fails) the caller's outline is drawn instead, never an invented spread.
 */
export default function TopicCountyMap({
  topicId,
  stateCode,
  scopeCity = null,
  scopeLabel,
  subject,
  positions,
  passages,
  cardSlot = null,
  labelledBy,
  onPickState,
  onDrill,
  onDrillStart,
  onTown,
  fallback,
  chrome = true,
  topicSlug,
  side = 'public',
  proposition,
  question = null,
  compare = 'all',
  neutral = 'exclude',
  compareControl = null,
  readingNotes = null,
}: Props) {
  const years = useInsightYears(topicSlug, stateCode)
  const heatConcern = useInsightHeatConcern(topicSlug, stateCode)
  const aspect = useStateAspect(stateCode)
  const places = useQuery({
    queryKey: ['topic-story', topicId, 'places', stateCode, side, proposition ?? ''],
    queryFn: () => fetchTopicPlaces(topicId, stateCode, { side, ...(proposition ? { proposition } : {}) }),
    // #2721: a new question or side keeps this map on screen (dimmed below) until its colours arrive; no skeleton flash.
    placeholderData: keepSameMap(topicId, stateCode),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const divergence = useQuery({
    queryKey: ['topic-story', topicId, 'divergence', stateCode, neutral, proposition ?? ''],
    queryFn: () => fetchTopicDivergence(topicId, { state: stateCode, neutral, ...(proposition ? { proposition } : {}) }),
    enabled: compare === 'divergence',
    placeholderData: keepSameMap(topicId, stateCode),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // #2212: the data-centers topic marks the state's sites, so the map shows where data centers are even where public comment
  // is too thin to colour it. The map draws without them while they load or if they fail.
  // #2233: one layer at a time, the reader's choice carried in `?layer=` (replace, so Back leaves the page, not the layer).
  const [params, setParams] = useSearchParams()
  const layer = parseLayer(params)
  const onLayer = (l: PickableLayer) =>
    setParams(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.set('layer', l)
        return next
      },
      { replace: true },
    )
  const sites = useQuery({
    queryKey: ['data-centers', 'site-points', stateCode],
    queryFn: () => fetchDataCenterSitePoints({ state: stateCode }),
    enabled: topicSlug === DATA_CENTERS_SLUG,
    staleTime: 30 * 60_000,
    retry: 1,
    select: (d): MapSite[] => (d.items ?? []).map(toMapSite),
  })
  // #2675: the homelessness story's locations layer: shelters (never a domestic violence shelter; the API leaves them out).
  const shelters = useQuery({
    queryKey: ['homeless-resources', 'shelter-points', stateCode],
    queryFn: () => fetchShelterPoints({ state: stateCode }),
    enabled: topicSlug === SHELTERS_SLUG,
    staleTime: 30 * 60_000,
    retry: 1,
    select: (d): MapSite[] => (d.items ?? []).map(toShelterSite),
  })
  // #2709: the Jobs and workforce story's locations layer: American Job Centers (placed ones only).
  const jobs = useQuery({
    queryKey: ['job-resources', 'points', stateCode],
    queryFn: () => fetchJobResourcePoints({ state: stateCode }),
    enabled: topicSlug === JOBS_SLUG,
    staleTime: 30 * 60_000,
    retry: 1,
    select: (d): MapSite[] => (d.points ?? []).map(toJobSite),
  })
  const isShelters = topicSlug === SHELTERS_SLUG
  const isJobs = topicSlug === JOBS_SLUG
  const locations = isJobs ? jobs : isShelters ? shelters : sites
  // #2400: the data-centers state map colours its towns from the same speaker counts that colour the state nationally
  // (`/data-centers/positions` → `by_place`, and `by_state` for the state-wide split). The map draws without them if they fail.
  const isDc = topicSlug === DATA_CENTERS_SLUG
  const dcPositions = useQuery({
    queryKey: ['data-centers', 'positions', 'by-place', stateCode],
    queryFn: () => fetchDataCenterPositions({ state: stateCode, limit: 1 }),
    enabled: isDc,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // #3006, #3025: a state with unit readings for the topic draws from them: meetings where the topic came up shade the
  // counties, and public comments (public only with evidence, a side only where the reading was sure) colour them. A
  // topic the unit readings don't cover is never asked; a state without them, or a failed request, keeps the map below.
  const unitWords = unitReadingWords(topicSlug)
  const unitReadings = useQuery({
    // Data centers keep their first key: other views of the same state share its cached answer.
    queryKey: isDc ? ['data-centers', 'unit-readings', stateCode] : ['topics', topicSlug ?? '', 'unit-readings', stateCode],
    queryFn: () => (isDc ? fetchDataCenterUnitReadings({ state: stateCode }) : fetchTopicUnitReadings({ topic: topicSlug ?? '', state: stateCode })),
    enabled: unitWords != null,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // #2721: a first switch to the divergence compare keeps the drawn map (dimmed) while it loads, rather than a skeleton.
  if (places.isPending || (isDc && dcPositions.isPending) || (unitWords != null && unitReadings.isPending)) return <MapSkeleton fit aspect={aspect} label={`Loading the map of ${scopeLabel}`} />
  // A failed place request is an error with a retry, never the outline with "not mapped yet" (#1971):
  // that note would be false when the places exist and the request only timed out.
  if (places.isError) return <MapSkeleton fit aspect={aspect} label={`Loading the map of ${scopeLabel}`} error onRetry={() => void places.refetch()} />
  const data = places.data
  const unitRows = unitWords ? unitReadingPlaces(unitReadings.data) : null
  if (unitRows)
    return (
      <StoryCountyMap
        stateCode={stateCode}
        scopeCity={scopeCity}
        scopeLabel={scopeLabel}
        byPlace={unitRows}
        // The title follows from the unit readings alone: the years and the top concern come from other tables, whose
        // meetings include ones these readings leave out, so they are not mixed into it. For the same reason a county
        // click lists its towns but not the older meetings list (no `meetingsTopic`).
        unplacedSplit={null}
        unplacedMeetings={unplacedDiscussionMeetings(unitReadings.data)}
        countsAre="comments"
        unsortedComments={placedUnclearComments(unitReadings.data)}
        subject={subject}
        leanSubject={unitWords?.leanSubject}
        sites={topicSites(topicSlug, locations.data)}
        sitesPending={(isDc || isShelters || isJobs) && locations.isPending}
        layer={layer}
        onLayer={onLayer}
        cameraLayer={topicSlug === CAMERAS_SLUG}
        healthLayer={topicSlug === HEALTH_SLUG}
        locationsLayer={isDc ? 'sites' : topicSlug === CAMERAS_SLUG ? 'cameras' : isShelters ? 'shelters' : isJobs ? 'jobs' : null}
        positionReading={null}
        compareControl={null}
        scopeNotes={<UnitReadingNotes data={unitReadings.data} part="counts" topicSlug={topicSlug} />}
        readingNotes={<UnitReadingNotes data={unitReadings.data} part="method" topicSlug={topicSlug} />}
        passages={passages}
        cardSlot={cardSlot}
        labelledBy={labelledBy}
        onPickState={onPickState}
        onDrill={onDrill}
        onDrillStart={onDrillStart}
        onTown={onTown}
        chrome={chrome}
      />
    )
  if (!data || !data.available || data.by_place.length === 0) {
    // #2229: a camera topic still has its camera locations where no meeting can be placed on a county.
    if (topicSlug === CAMERAS_SLUG) return <CameraLayerFrame stateCode={stateCode} scopeLabel={scopeLabel} controls={null} note={layerNote({ layer: 'cameras', fellBack: true })} />
    return <>{fallback}</>
  }
  // The topic's words only where some meeting here was read; otherwise the map shows meetings only.
  const read = data.by_place.some((p) => p.lean_meetings > 0)
  // The v4 reading (#2016): its own colours and key, whatever the topic's old position words are. by_county may be empty.
  const v4 = data.reading === 'v4'
  // #2400: a data-centers state the topic reading leaves uncoloured takes the speaker counts that colour it nationally.
  // v1: merged into the places with no side of their own (never into a read state, whose counts are meetings). v4: the
  // published readings keep the map wherever they colour something; where they colour nothing, the map draws speakers
  // instead, with the v4 menu and notes left off so the key and the colours speak for the same counts.
  const v4Coloured = v4 && v4HasSides(data.by_place, data.by_county)
  const dcSpeakers = isDc && v4 && !v4Coloured ? speakerPlaces(data.by_place, dcPositions.data?.by_place) : null
  const dcMode = dcSpeakers != null && placesHaveSides(dcSpeakers)
  // #2961: any other topic whose reading colours nothing here draws what the public said at the microphone: for, against,
  // asked a question or no side, per government (topic_place_comment). Where nobody took a side, the meetings shading stays.
  const commentRows = !isDc && !dcMode && (v4 ? !v4Coloured : !read) ? commentPlaces(data.by_place) : null
  const commentMode = commentRows != null && placesHaveSides(commentRows)
  const speakerMode = dcMode || commentMode
  const byPlace = dcMode ? dcSpeakers : commentMode ? commentRows : isDc && !v4 ? mergePositionPlaces(data.by_place, dcPositions.data?.by_place) : data.by_place
  const readingShown = v4 && !speakerMode
  // The state-wide split when none of it could be placed on a town: the map then shows the towns and says the split.
  const unplacedSplit = isDc && !v4Coloured ? unplacedStateSplit(dcSpeakers ?? byPlace, stateSplitOf(dcPositions.data?.by_state, stateCode)) : null
  // #2721: while a new reading loads over the kept one, the map dims a little instead of flashing.
  const refreshing = places.isPlaceholderData || (compare === 'divergence' && (divergence.isPlaceholderData || divergence.isPending))
  return (
    <div className="transition-opacity duration-200" style={{ opacity: refreshing ? 0.6 : 1 }} aria-busy={refreshing || undefined} data-map-refreshing={refreshing ? '' : undefined}>
    <StoryCountyMap
      stateCode={stateCode}
      scopeCity={scopeCity}
      scopeLabel={scopeLabel}
      byPlace={byPlace}
      unplacedSplit={unplacedSplit}
      unplacedMeetings={data.unplaced_meetings}
      subject={subject}
      positions={read && !v4 && !speakerMode ? positions : undefined}
      sites={topicSites(topicSlug, locations.data)}
      sitesPending={(topicSlug === DATA_CENTERS_SLUG || isShelters || isJobs) && locations.isPending}
      layer={layer}
      onLayer={onLayer}
      cameraLayer={topicSlug === CAMERAS_SLUG}
      healthLayer={topicSlug === HEALTH_SLUG}
      locationsLayer={topicSlug === DATA_CENTERS_SLUG ? 'sites' : topicSlug === CAMERAS_SLUG ? 'cameras' : isShelters ? 'shelters' : isJobs ? 'jobs' : null}
      positionReading={readingShown ? { side, byCounty: data.by_county ?? [], stateArea: data.state_area ?? null, compare, neutral, divergence: divergence.data ?? null, question, proposition: data.proposition ?? proposition ?? null, colourWords: colourWordsFor(data.proposition, data.propositions) } : null}
      compareControl={speakerMode ? null : compareControl}
      readingNotes={speakerMode ? null : readingNotes}
      passages={passages}
      cardSlot={cardSlot}
      labelledBy={labelledBy}
      onPickState={onPickState}
      onDrill={onDrill}
      onDrillStart={onDrillStart}
      onTown={onTown}
      meetingsTopic={onTown ? topicId : undefined}
      chrome={chrome}
      insightExtras={{ years, ...heatConcern }}
    />
    </div>
  )
}
