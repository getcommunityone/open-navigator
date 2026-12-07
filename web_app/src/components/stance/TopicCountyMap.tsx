import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { layerNote, parseLayer, type PickableLayer } from './mapLayer'
import CameraLayerFrame from './CameraLayerFrame'
import type { ReactNode } from 'react'
import { fetchTopicDivergence, fetchTopicPlaces, type TopicCompare, type TopicNeutral, type TopicSide } from '../../api/topics'
import type { TopicPositions } from '../../utils/topicPositions'
import StoryCountyMap from './StoryCountyMap'
import MapSkeleton, { useStateAspect } from './MapSkeleton'
import { useInsightYears } from '../chart/useInsightYears'
import { useInsightHeatConcern } from '../chart/useInsightHeatConcern'
import type { MapPassage } from './StoryDotMap'
import { fetchDataCenterSitePoints } from '../../api/dataCenters'
import { toMapSite, type MapSite } from './siteMarkers'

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
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const divergence = useQuery({
    queryKey: ['topic-story', topicId, 'divergence', stateCode, neutral, proposition ?? ''],
    queryFn: () => fetchTopicDivergence(topicId, { state: stateCode, neutral, ...(proposition ? { proposition } : {}) }),
    enabled: compare === 'divergence',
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
  if (places.isPending || (compare === 'divergence' && divergence.isPending)) return <MapSkeleton fit aspect={aspect} label={`Loading the map of ${scopeLabel}`} />
  // A failed place request is an error with a retry, never the outline with "not mapped yet" (#1971):
  // that note would be false when the places exist and the request only timed out.
  if (places.isError) return <MapSkeleton fit aspect={aspect} label={`Loading the map of ${scopeLabel}`} error onRetry={() => void places.refetch()} />
  const data = places.data
  if (!data || !data.available || data.by_place.length === 0) {
    // #2229: a camera topic still has its camera locations where no meeting can be placed on a county.
    if (topicSlug === CAMERAS_SLUG) return <CameraLayerFrame stateCode={stateCode} scopeLabel={scopeLabel} controls={null} note={layerNote({ layer: 'cameras', fellBack: true })} />
    return <>{fallback}</>
  }
  // The topic's words only where some meeting here was read; otherwise the map shows meetings only.
  const read = data.by_place.some((p) => p.lean_meetings > 0)
  // The v4 reading (#2016): its own colours and key, whatever the topic's old position words are. by_county may be empty.
  const v4 = data.reading === 'v4'
  return (
    <StoryCountyMap
      stateCode={stateCode}
      scopeCity={scopeCity}
      scopeLabel={scopeLabel}
      byPlace={data.by_place}
      unplacedMeetings={data.unplaced_meetings}
      subject={subject}
      positions={read && !v4 ? positions : undefined}
      sites={sites.data ?? null}
      sitesPending={topicSlug === DATA_CENTERS_SLUG && sites.isPending}
      layer={layer}
      onLayer={onLayer}
      cameraLayer={topicSlug === CAMERAS_SLUG}
      locationsLayer={topicSlug === DATA_CENTERS_SLUG ? 'sites' : topicSlug === CAMERAS_SLUG ? 'cameras' : null}
      positionReading={v4 ? { side, byCounty: data.by_county ?? [], stateArea: data.state_area ?? null, compare, neutral, divergence: divergence.data ?? null, question, proposition: data.proposition ?? proposition ?? null } : null}
      compareControl={compareControl}
      readingNotes={readingNotes}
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
  )
}
