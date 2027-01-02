import TopicSitePage, { NOTHING_YET } from '../components/topic-site/TopicSitePage'
import { ALL_SCREENS, createActiveScreenStore } from '../components/stance/ActiveScreen'
import { resolveSectionTown, sectionOfScreen, siteHref, type ActiveSite } from '../topicSites/topicSites'
import { useSavedLocation } from '../contexts/LocationContext'
import { placeToScope } from '../utils/placeScope'
import HowCalculated from '../components/stance/HowCalculated'
import NeutralLineNote from '../components/NeutralLineNote'
import { foldPlacePossessive, placeWithPossessive } from '../utils/captionPlace'
import { busyProps } from '../components/loading/words'
import { lazy, Suspense, useCallback, useMemo, useRef, useState, type ReactNode } from 'react'
import { Link, Navigate, useNavigate, useParams } from 'react-router-dom'
import { useStorySearchParams } from '../hooks/useStorySearchParams'
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { fetchTopicStatus, fetchTopicCaptionFacts, fetchTopicDecisions, fetchTopicMeetings, fetchTopicStates } from '../api/topics'
import { decisionsSummary, saidSummary } from '../utils/saidCards'
import { DecisionPanel, SaidQuoteCard } from '../components/stance/TopicRecordCards'
import { companySearchTerm } from '../utils/companySearchTerm'
import { positionVerdict, spokeOf, questionPositions, topicPositions } from '../utils/topicPositions'
import {
  CAPTION_COPY,
  HATES_MIN_MEETINGS,
  captionSubhead,
  pickCaption,
  positionCounts,
  whoOf,
  withTopicBlank,
  type Caption,
} from '../utils/storyCaption'
import { storyCloseHref, storyStartHref, storyTopicOptions } from '../utils/storyNav'
import { positionsContext, positionsHeadline } from '../utils/positionsScreen'
import { TOPIC_STORY_SCREENS, planTopicScreens, type ScreenAvailability, type TopicScreenId } from '../utils/topicStoryScreens'
import {
  actionsAvailability,
  billsAvailability,
  nonprofitsAvailability,
  outcomesAvailability,
  positionsAvailability,
  upcomingAvailability,
  type LoadState,
} from '../utils/storyScreenOmit'
import type { TopicStoryDef } from '../utils/topicStories'
import { scopeQuery, type StoryScope } from '../utils/dataStory'
import { composeShareCopy, screenShareParts, sharePlaceLabel } from '../utils/storyShareCopy'
import { useExactDocumentTitle } from '../utils/useDocumentTitle'
import { useTopicStories } from '../hooks/useTopicStories'
import { useIdleNudge } from '../hooks/useIdleNudge'
import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion'
import { highlightSnippet } from '../lib/highlight'
import { STATE_CODES } from '../lib/usStates'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { NUDGE_ENTRANCE_MS } from '../utils/idleNudge'
import { useStoryScope, type StoryScopeState } from '../hooks/useStoryScope'
import PageSkeleton from '../components/loading/PageSkeleton'
import ReadingScope from '../components/stance/ReadingScope'
import { DEFAULT_SIDE } from '../components/home/readingKey'
import { useTopicReading } from '../hooks/useTopicReading'
import SurveyMap from '../components/stance/SurveyMap'
import { topicStateQuotes } from '../utils/topicStateQuotes'
import StoryStatesMap from '../components/home/StoryStatesMap'
import TopicCountyMap from '../components/stance/TopicCountyMap'
import { ENTERTAINMENT_SLUG, HEALTH_SLUG, JOBS_SLUG, SHELTERS_SLUG, TRAFFIC_SLUG, stationKindOf } from '../components/stance/mapLayer'
import MapDrillBar from '../components/stance/MapDrillBar'
import { useMapDrill } from '../hooks/useMapDrill'
import { MAP_COUNTY_PARAM, MAP_STATE_PARAM } from '../utils/mapDrill'
import type { MapPassage } from '../components/stance/StoryDotMap'
import { overviewLead } from '../utils/overviewLead'
import TimelineChart, { useScopeCityLabel } from '../components/stance/TimelineChart'
import HeatYearBoxes from '../components/stance/HeatYearBoxes'
import DumbbellChart from '../components/stance/DumbbellChart'
import PlaceControl from '../components/stance/PlaceControl'
import ProgressPips from '../components/stance/ProgressPips'
import StoryClose from '../components/stance/StoryClose'
import { useBoxFlight } from '../components/stance/BoxFlightProvider'
import { useStoryBoxTransition } from '../components/stance/useStoryBoxTransition'
import ScopeBar from '../components/stance/ScopeBar'
import ScopeNote from '../components/stance/ScopeNote'
import { StoryBottomBar } from '../components/stance/StoryProgress'
import StoryShortcuts, { useStoryEvents } from '../components/stance/StoryShortcuts'
import SentenceHeading from '../components/stance/SentenceHeading'
import StoryScreenFrame from '../components/stance/StoryScreenFrame'
import TopicPositionsBreakdown from '../components/stance/TopicPositionsBreakdown'
import StoryNextButton from '../components/stance/StoryNextButton'
import { useStoryScreens } from '../components/stance/useStoryScreens'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { useSettledScreens } from '../hooks/useSettledScreens'
import { actsKey } from '../components/stance/useActs'
import LegislationMap from '../components/stance/LegislationMap'
import LocalActionsTracker from '../components/stance/LocalActionsTracker'
import PositionBreakdown from '../components/stance/PositionBreakdown'
import { fetchTopicLegislation, fetchTopicLocalActions } from '../api/topicPolicy'
import UpcomingPanel from '../components/stance/UpcomingPanel'
import BallotMeasuresPanel from '../components/stance/BallotMeasuresPanel'
import MovingPanel from '../components/stance/MovingPanel'
import { useTopicConferences } from '../hooks/useTopicConferences'
import { conferencesAvailability, conferencesHeadline } from '../utils/topicConferences'
import LocalGroupsPanel, { LOCAL_GROUPS_SIDE_NOTE } from '../components/stance/LocalGroupsPanel'
import { useTopicLocalGroups } from '../hooks/useTopicLocalGroups'
import { LOCAL_GROUPS_TOPIC, localGroupsAvailability } from '../utils/topicLocalGroups'
import { useTopicMoving } from '../hooks/useTopicMoving'
import { movingAvailability, movingHeadline } from '../utils/topicMoving'
import { useTopicBallotMeasures } from '../hooks/useTopicBallotMeasures'
import { ballotAvailability, ballotHeadline } from '../utils/ballotMeasures'
import NextStepsPanel from '../components/stance/NextStepsPanel'
import BookHealthAppointment from '../components/actions/BookHealthAppointment'
import NewsBlock from '../components/stance/NewsBlock'
import NonprofitsPanel from '../components/stance/NonprofitsPanel'
import { useTopicOrganizations } from '../hooks/useTopicOrganizations'
import { nonprofitsHeadline } from '../utils/topicOrganizations'
import { useTopicUpcoming } from '../hooks/useTopicUpcoming'
import { upcomingHeadline } from '../utils/topicUpcoming'
import OutcomesChain from '../components/stance/OutcomesChain'
import { useTopicOutcomes } from '../hooks/useTopicOutcomes'
import { outcomesHeadline, type ChainMeetings } from '../utils/topicOutcomes'
import { actionLabels, shadeStates, STATUS_LABEL, yearSpan } from '../utils/topicPolicy'
import '../styles/folio.css'
import '../styles/stance.css'
import '../styles/story-actions.css'
import '../styles/topic-story.css'
import { HOUSE_STYLE } from '../utils/houseTheme'
import ScreenBoxes from '../components/stance/ScreenBoxes'
import UpcomingBoxes from '../components/stance/UpcomingBoxes'
import FollowTargetButton from '../components/FollowTargetButton'
import { actionsBoxes, billsBoxes, decidedBoxes, nonprofitsBoxes, recapBoxes, saidBoxes } from '../utils/screenBoxes'
import { storyHref } from '../utils/storyPath'

/** A site page has no story screens to page through (#5254). One array, so nothing sets itself up again on each render. */
const NO_SCREENS: { id: TopicScreenId }[] = []

// Lazy: the panel pulls in leaflet, which needs `window` at import and is only wanted on the Conferences screen.
const ConferencesPanel = lazy(() => import('../components/stance/ConferencesPanel'))

/**
 * A topic story (#1013): one curated topic's meetings, told from the transcript record. Since #1224 it is told screen by
 * screen like the Data Center Story (the shared screen machine `useStoryScreens`, the same top bar, progress segments,
 * Back/Next, keys and swipe): a cover, then Overview (the state box map), Over time, Who spoke, State bills, Votes (#1274),
 * Companies, What was said,
 * Decisions and a Recap. Every screen is built from data the topic has (utils/topicStoryScreens); one with nothing on record
 * for the place drops out and the cover says so. Everything shown is counted or quoted from `topic_transcript_link`, the AI
 * reading (`topic_meeting_lean`) and the decisions search for the topic.
 */
// The stories are derived from the topic catalog (#1133): every curated topic with linked meetings (utils/topicStories).

const fmt = (n: number) => n.toLocaleString('en-US')
const fmtDate = (d?: string | null) => {
  if (!d) return null
  const t = new Date(`${d.slice(0, 10)}T12:00:00`)
  return Number.isNaN(t.getTime()) ? null : t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}
const meetingsWord = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`

interface PlatformCompany {
  master_org_id: string
  company_name: string
  aliases: string[]
  website_url: string | null
  meetings: number
  decisions: number
  newest: { title: string | null; date: string | null; jurisdiction_name: string | null; state_code: string | null; url: string | null; evidence: string | null } | null
}

const PAGE = 8
/** Decisions shown before "Show more decisions". useStoryQualityReport reads the same page under the same key. */
const DECISIONS_FIRST = 6
/** Behind the "i" on the Decisions screen (#6071): what is counted, and what isn't. */
const DECISIONS_BASIS =
  "A decision counts as on the topic when its headline names the topic. We count debated decisions and items approved without debate from the recordings we have read, and votes recorded by Open Publica. Purchases, training and other matters that only share the topic's words are in passing, as is a decision that mentions the topic only in its details. School board recordings, and meetings we have not read, are not counted."
const COUNTED_FROM = /Counted from local meeting recordings/
const COUNTED_LINE = 'Counted from local meeting recordings and transcripts that mention the topic.'

const avail = (q: { isPending: boolean; isError: boolean }, has: () => boolean): ScreenAvailability =>
  q.isPending ? 'loading' : q.isError ? 'error' : has() ? 'ready' : 'empty'

/** Resolves the story from the topic catalog, then tells it; keyed by the topic so another topic starts fresh. */
export default function TopicStory({ slug: slugProp, site = null }: { slug?: string; /** A page of the topic's own site, instead of the story (#5254). */ site?: ActiveSite | null }) {
  const params = useParams<{ storyId?: string }>()
  const [sp] = useStorySearchParams()
  const ref = slugProp ?? params.storyId ?? ''
  // #1851: the registry decides first. The data routes serve any id they are given, so a merged or retired theme is
  // handled here before anything loads.
  const statusQ = useQuery({
    queryKey: ['topic-status', ref],
    queryFn: () => fetchTopicStatus(ref),
    enabled: ref !== '',
    staleTime: 30 * 60_000,
    retry: (n, err) => (err as { response?: { status?: number } })?.response?.status !== 404 && n < 1,
  })
  const topicStories = useTopicStories()
  const def = topicStories.stories[ref]
  const search = sp.toString() ? `?${sp.toString()}` : ''
  const status = statusQ.data
  if (status?.status === 'merged' && status.merged_into) {
    // Every current param (state, city, screen...) travels with the redirect.
    return <Navigate to={`/stories/${encodeURIComponent(status.merged_into)}${search}`} replace />
  }
  if (status?.status === 'inactive') {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16" data-testid="topic-inactive">
        <h1 className="text-2xl font-bold text-stone-900">This topic isn't published yet.</h1>
        <Link to="/browse-topics" className="text-teal-700 underline">
          Browse the published topics
        </Link>
      </div>
    )
  }
  if (status?.status === 'retired') {
    const q = new URLSearchParams()
    const term = status.name ?? status.query_id ?? ref
    q.set('q', term.replace(/-/g, ' '))
    for (const key of ['state', 'city']) {
      const v = sp.get(key)
      if (v) q.set(key, v)
    }
    return (
      <div className="mx-auto max-w-3xl px-4 py-16" data-testid="topic-retired">
        <p className="text-stone-700">This topic was retired: it covered routine procedure rather than decisions.</p>
        <Link to={`/search?${q.toString()}`} className="text-teal-700 underline">
          Search for {term.replace(/-/g, ' ')}
        </Link>
      </div>
    )
  }
  if (statusQ.isPending && ref !== '') {
    const raw = (sp.get('state') ?? '').trim().toUpperCase()
    const where = STATE_CODES.includes(raw) ? (STATE_CODE_TO_NAME[raw] ?? raw) : 'the United States'
    return (
      <div className="folio stance-game stance-story" style={HOUSE_STYLE}>
        <PageSkeleton what={`the story for ${where}`} />
      </div>
    )
  }
  if (statusQ.isError && (statusQ.error as { response?: { status?: number } })?.response?.status === 404) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        <h1 className="text-2xl font-bold text-stone-900">That story isn't available.</h1>
        <Link to="/stories" className="text-teal-700 underline">
          See all data stories
        </Link>
      </div>
    )
  }
  if (!def && topicStories.pending) {
    return (
      <div className="folio stance-game stance-story" style={HOUSE_STYLE}>
        <PageSkeleton what="the story" />
      </div>
    )
  }
  if (!def) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        <h1 className="text-2xl font-bold text-stone-900">{topicStories.failed ? 'This story could not be loaded right now.' : "That story isn't available."}</h1>
        <Link to="/stories" className="text-teal-700 underline">
          See all data stories
        </Link>
      </div>
    )
  }
  return <TopicStoryScoped key={def.slug} def={def} live={topicStories.live} site={site} />
}

/**
 * The level the story speaks for, settled before the story mounts (#1578, as #1564 for the Data Center story). A city or
 * state with fewer than 5 meetings on the topic steps up (#1285, `useStoryScope`); starting the screens' queries at the
 * asked place and then stepping up fetched them twice. Once the story is showing, a new place keeps it on its last settled
 * scope until the new level is known, so a place change never blanks the page.
 */
function TopicStoryScoped({ def, live, site }: { def: TopicStoryDef; live: ReturnType<typeof useTopicStories>['live']; site: ActiveSite | null }) {
  const [sp] = useStorySearchParams()
  const saved = placeToScope(useSavedLocation())
  const savedTown = saved?.city ? { stateCode: saved.stateCode, city: saved.city } : null
  const raw = (sp.get('state') ?? '').trim().toUpperCase()
  const askedState = STATE_CODES.includes(raw) ? raw : null
  const askedCity = askedState ? (sp.get('city') ?? '').trim() || null : null
  const effectiveTown = site && !site.section?.national ? resolveSectionTown(site.section, { stateCode: askedState, city: askedCity }, savedTown) : null
  const scopeState = site?.section?.national ? null : (effectiveTown?.stateCode ?? askedState)
  const scopeCity = site?.section?.national ? null : (effectiveTown?.city ?? askedCity)
  const asked = useStoryScope(def.slug, CAPTION_COPY[def.slug]?.topic ?? def.subject.toLowerCase(), scopeState, scopeCity)
  const current = { scope: asked, cityAsked: scopeCity }
  const lastSettled = useRef<typeof current | null>(null)
  if (asked.settled) lastSettled.current = current
  const place = asked.settled ? current : lastSettled.current
  if (!place) {
    const stateDisplay = scopeState ? (STATE_CODE_TO_NAME[scopeState] ?? scopeState) : null
    const where = scopeCity && stateDisplay ? `${scopeCity}, ${stateDisplay}` : (stateDisplay ?? 'the United States')
    return (
      <div className="folio stance-game stance-story" style={HOUSE_STYLE}>
        <PageSkeleton what={`the story for ${where}`} />
      </div>
    )
  }
  return <TopicStoryScreens def={def} live={live} placeScope={place.scope} cityAsked={place.cityAsked} site={site} />
}

function TopicStoryScreens({ def, live, placeScope, cityAsked, site }: {
  def: TopicStoryDef
  live: ReturnType<typeof useTopicStories>['live']
  placeScope: StoryScopeState
  cityAsked: string | null
  site: ActiveSite | null
}) {
  const [sp, setSp] = useStorySearchParams()
  const navigate = useNavigate()
  const reduced = usePrefersReducedMotion()
  const stateCode = placeScope.effective.stateCode ?? null
  const stateName = placeScope.effective.stateName ?? (stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null)
  const city = placeScope.effective.city ?? null
  // The label names the API's canonical city once the timeline answers (#2175); queries keep the city asked.
  const cityName = useScopeCityLabel(def.slug, stateCode, city) ?? city
  const label = city && stateName ? `${cityName}, ${stateName}` : (stateName ?? 'National')
  const stateLabel = stateName ?? 'National'
  // The scope every story link carries (#1186): keeps the effective state + city so links and labels move together.
  const scopeQ = scopeQuery({ stateCode: stateCode ?? undefined, city })
  const scope: StoryScope = useMemo(() => ({ stateCode: stateCode ?? undefined, stateName, city, cityLabel: cityName }), [stateCode, stateName, city, cityName])
  const scopeKey = `${stateCode ?? ''}|${city ?? ''}`
  const screenParam = sp.get('screen') ?? ''
  const subject = def.subject.toLowerCase()
  const topicWord = CAPTION_COPY[def.slug]?.topic ?? subject

  // What the map compares (#2038): ?compare=all|public|officials|divergence and &neutral=exclude|include (old ?side= links
  // still work), carried in the URL so the label, the data and a refresh agree. The data is read for the side that matches
  // (all -> all, public -> public, officials -> council; divergence colours by the public and highlights where the officials
  // took the opposite side). ?proposition= is honoured when present; the API default (the topic's first) otherwise.
  const reading = useTopicReading({ topicId: def.topicId, sp, setSp, scope: { stateCode, city } })
  const { choice, compare, propositionParam, side, carryReading, v4, stance, positionReading, statusLine, compareControl, readingNotes } = reading
  // A chosen question (#2080) brings its own words: on it, for and against mean for or against that action.
  const words = reading.chosenQuestion ? questionPositions(topicPositions(def.slug), reading.chosenQuestion) : topicPositions(def.slug)

  // The place in the address, which a site page's links and its town pages keep even where the counts step up (#5254).
  const saved = placeToScope(useSavedLocation())
  const savedTown = saved?.city ? { stateCode: saved.stateCode, city: saved.city } : null
  const rawState = (sp.get('state') ?? '').trim().toUpperCase()
  const askedState = STATE_CODES.includes(rawState) ? rawState : null
  const askedCity = askedState ? (sp.get('city') ?? '').trim() || null : null
  const siteTown = site && !site.section?.national ? resolveSectionTown(site.section, { stateCode: askedState, city: askedCity }, savedTown) : null
  const sitePlaceState = site?.section?.national ? null : (siteTown?.stateCode ?? askedState)
  const sitePlaceCity = site?.section?.national ? null : (siteTown?.city ?? askedCity)
  const askedLabel = sitePlaceState ? `${sitePlaceCity ? `${sitePlaceCity}, ` : ''}${STATE_CODE_TO_NAME[sitePlaceState] ?? sitePlaceState}` : 'National'
  const siteStore = useMemo(() => {
    const s = createActiveScreenStore()
    s.set(ALL_SCREENS)
    return s
  }, [])

  const [placeOpen, setPlaceOpen] = useState(false)
  const applyPlace = useCallback(
    (code: string | null, community: string | null) => {
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          if (code) n.set('state', code)
          else n.delete('state')
          if (code && community) n.set('city', community)
          else n.delete('city')
          // A place change always restarts on Overview (#1367); never keep the old place's ?screen=.
          if (site) n.delete('screen')
          else n.set('screen', 'overview')
          // #2332: a new story place resets the map's own drill, so the map follows the place chosen.
          n.delete(MAP_STATE_PARAM)
          n.delete(MAP_COUNTY_PARAM)
          return n
        },
        { replace: true },
      )
    },
    [setSp, site],
  )

  // The map always shows the whole country (each state its own count); the headline and lists follow the scope.
  // #2960: the counts that colour the map come on their own (no passages, about 0.2 s); the hover quotes follow and
  // never hold the map back (the passages took 1 to 6 s).
  const nationalCounts = useQuery({
    queryKey: ['topic-story', def.topicId, 'states', 0],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 0 }),
    staleTime: 5 * 60_000,
  })
  const national = useQuery({
    queryKey: ['topic-story', def.topicId, 'states', 3],
    queryFn: () => fetchTopicStates(def.topicId, { quotes_per_state: 3 }),
    staleTime: 5 * 60_000,
  })
  // The headline's facts (#1125), keyed on the scope so the label and the numbers move together (#1186).
  const captionQ = useQuery({
    // The default reading shares the home strip's cache key; a chosen side or proposition gets its own (the label and the data move together).
    queryKey: ['caption-facts', def.slug, stateCode ?? '', city ?? '', ...(side !== DEFAULT_SIDE || propositionParam ? [side, propositionParam ?? ''] : [])],
    queryFn: () => fetchTopicCaptionFacts(def.slug, stateCode ?? undefined, city, { side, ...(propositionParam ? { proposition: propositionParam } : {}) }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const quotes = useMemo(() => topicStateQuotes(national.data?.newest, def.slug, topicWord), [national.data, def.slug, topicWord])
  const meetings = useInfiniteQuery({
    // People first (#1293): meetings where the public took a position, then a vote or a named person, then the rest.
    queryKey: ['topic-story', def.topicId, 'meetings', stateCode ?? '', city ?? '', 'people', side, propositionParam ?? ''],
    queryFn: ({ pageParam }) =>
      fetchTopicMeetings(def.topicId, {
        state: stateCode ?? undefined,
        city: city ?? undefined,
        limit: PAGE,
        offset: pageParam,
        sort: 'people',
        side,
        ...(propositionParam ? { proposition: propositionParam } : {}),
      }),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const seen = pages.reduce((a, p) => a + p.items.length, 0)
      return seen < last.total ? seen : undefined
    },
  })
  // The county map's hover quotes (#1349): the scope's meeting passages already loaded for "What was said".
  const mapPassages = useMemo<MapPassage[]>(
    () =>
      (meetings.data?.pages.flatMap((p) => p.items) ?? [])
        .filter((m) => m.excerpt)
        .map((m) => ({
          state_code: m.state_code,
          jurisdiction_name: m.jurisdiction_name ?? m.city,
          meeting_date: m.date ?? null,
          meeting_title: m.title ?? null,
          evidence: m.excerpt,
          video_url: m.video_url ?? null,
          video_id: m.video_id ?? null,
          audio_url: m.audio_url ?? null,
          speaker_display_name: m.speaker_display_name ?? null,
          speaker_role: m.speaker_role ?? null,
        })),
    [meetings.data],
  )
  // Decisions on the topic and ones that only mention it (#1293): a keyword hit is not a decision on the topic.
  const decisions = useQuery({
    queryKey: ['topic-story', def.topicId, 'decisions', stateCode ?? '', city ?? '', 'split'],
    queryFn: () => fetchTopicDecisions(def.topicId, { state: stateCode ?? undefined, city: city ?? undefined, limit: DECISIONS_FIRST }),
  })
  // "Show more decisions" (#6071): the rest of the decisions on the topic, read only when asked for.
  const moreDecisions = useInfiniteQuery({
    queryKey: ['topic-story', def.topicId, 'decisions-more', stateCode ?? '', city ?? ''],
    queryFn: ({ pageParam }) => fetchTopicDecisions(def.topicId, { state: stateCode ?? undefined, city: city ?? undefined, limit: 12, offset: pageParam }),
    initialPageParam: DECISIONS_FIRST,
    getNextPageParam: (last, pages) => {
      const seen = DECISIONS_FIRST + pages.reduce((a, p) => a + p.on_topic.length, 0)
      return last.on_topic.length > 0 && seen < last.on_topic_total ? seen : undefined
    },
    enabled: false,
  })
  // The platform companies named in this scope's meetings and decisions (#1015).
  const companies = useQuery({
    queryKey: ['topic-story', def.topicId, 'companies', stateCode ?? ''],
    queryFn: async () =>
      ((await api.get(def.companiesPath!, { params: stateCode ? { state: stateCode } : {} })).data?.companies ?? []) as PlatformCompany[],
    enabled: Boolean(def.companiesPath),
    staleTime: 5 * 60_000,
  })

  // State bills (#1274): national counts (the map shows every state; the scoped state is outlined and opened). Same query
  // keys as LegislationMap / LocalActionsTracker, so the screen and its chart share one request.
  const legislation = useQuery({
    queryKey: ['topic-legislation', def.slug],
    queryFn: () => fetchTopicLegislation(def.slug),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const localActions = useQuery({
    queryKey: ['topic-local-actions', def.slug, stateCode ?? 'national'],
    queryFn: () => fetchTopicLocalActions(def.slug, stateCode ?? undefined),
    staleTime: 5 * 60_000,
    retry: 1,
  })

  // How voters decided (#2105): statewide ballot measures, tracked by state; the same cache entry as the screen's panel.
  const ballot = useTopicBallotMeasures(def.slug, stateCode)
  // Where it's moving (#2182): places active on it in the last weeks; the same cache entry as the screen's panel.
  const moving = useTopicMoving(def.slug, stateCode)
  // Conferences (#2189): the same cache entry as the screen's panel.
  const conferences = useTopicConferences(def.slug, stateCode)
  // Local groups against Flock cameras (#2235): only on the license plate reader story; the same cache entry as the panel.
  const hasGroups = def.slug === LOCAL_GROUPS_TOPIC
  const groupsCity = stateCode ? (city ?? cityAsked) : null
  const localGroups = useTopicLocalGroups(def.slug, stateCode, groupsCity, hasGroups)
  // What's coming up (#1302): the same query (and cache entry) as the screen's panel.
  const upcoming = useTopicUpcoming(def.slug, stateCode, city)
  // Who's working on this (#1345): the same query (and cache entry) as the screen's panel.
  const nonprofits = useTopicOrganizations(def.slug, stateCode, city)
  // What happened next (#1314): the chain's counts, shared with the screen's panel.
  const outcomes = useTopicOutcomes(def.slug, stateCode, city)

  // --- which screens the place has ---------------------------------------------------------------------------------------
  const facts = captionQ.data
  const meetingCount = facts?.meetings ?? 0
  const counts = useMemo(() => positionCounts(facts, facts?.meetings), [facts])
  const items = meetings.data?.pages.flatMap((p) => p.items) ?? []
  const total = meetings.data?.pages[0]?.total ?? 0
  const named = (companies.data ?? []).filter((c) => c.meetings + c.decisions > 0)
  const loadOf = (q: { isPending: boolean; isError: boolean }): LoadState => (q.isPending ? 'loading' : q.isError ? 'error' : 'ready')
  const availability: Partial<Record<TopicScreenId, ScreenAvailability>> = {
    moving: movingAvailability(loadOf(moving), moving.data),
    upcoming: upcomingAvailability(loadOf(upcoming), upcoming.data),
    conferences: conferencesAvailability(loadOf(conferences), conferences.data),
    nonprofits: nonprofitsAvailability(loadOf(nonprofits), nonprofits.data),
    groups: localGroupsAvailability(def.slug, hasGroups ? loadOf(localGroups) : 'ready', localGroups.data),
    outcomes: outcomesAvailability(loadOf(outcomes), outcomes.data),
    timeline: avail(captionQ, () => meetingCount > 0),
    positions: positionsAvailability(loadOf(captionQ), counts),
    bills: billsAvailability(loadOf(legislation), legislation.data, stateCode),
    ballot: ballotAvailability(loadOf(ballot), ballot.data),
    actions: actionsAvailability(loadOf(localActions), localActions.data),
    companies: def.companiesPath ? avail(companies, () => named.length > 0) : 'absent',
    said: avail(meetings, () => total > 0),
    decided: avail(decisions, () => (decisions.data?.total ?? 0) > 0),
  }
  const availKey = JSON.stringify(availability)
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const plan = useMemo(() => planTopicScreens(availability), [availKey])
  // The same array while the same screens are in the story: a screen's data going from loading to ready must not count as
  // a new set of screens (that re-lands the page and can swallow a move made meanwhile, as DataStory keys on keepKey).
  // On a wide screen the set is decided once (#1757): every screen not absent is held until each request that decides
  // the set has answered (or 2.5 s), then the empty ones drop in one step. A phone takes the live plan.
  const wideScreen = useMediaQuery('(min-width: 768px)')
  const holdPlan = useMemo(
    () => planTopicScreens(Object.fromEntries(Object.entries(availability).map(([k, v]) => [k, v === 'empty' || v === 'uniform' ? 'ready' : v]))),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [availKey],
  )
  const settledIds = useSettledScreens({
    settle: wideScreen && !reduced,
    resetKey: `${def.slug}|${scopeKey}`,
    holdIds: holdPlan.screens.map((s) => s.id),
    keptIds: plan.screens.map((s) => s.id),
    ready: !Object.values(availability).includes('loading'),
  })
  const keepKey = settledIds.join()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const screens = useMemo(() => holdPlan.screens.filter((s) => settledIds.includes(s.id)), [keepKey, holdPlan])
  const n = screens.length

  // The screen machine shared with the Data Center Story: landing, ?screen=, keys, the sideways swipe and re-aimed jumps.
  const { rootRef, wide, mode, active, activeRef, goTo } = useStoryScreens({
    // A site page scrolls like any page: it has no screens to land on, page through or write to the address (#5254).
    screens: site ? NO_SCREENS : screens,
    screenParam,
    setSp,
    scopeKey,
    resetKey: def.slug,
    dialogOpen: placeOpen,
    reduced,
    plain: Boolean(site),
  })
  useStoryEvents(site ? null : def.slug, screens[active]?.id)
  const boxFlight = useBoxFlight()
  useStoryBoxTransition(rootRef, active, reduced)
  useIdleNudge({ rootRef, screen: `[data-panel="${active}"]`, resetKey: active, entranceMs: NUDGE_ENTRANCE_MS })

  // --- the title --------------------------------------------------------------------------------------------------------
  const caption: Caption = pickCaption(def.slug, facts, scope, reading.chosenQuestion ? words : null)
  const noMeetings = captionQ.isSuccess && facts?.meetings === 0
  // Place first at a place scope: "California has no meetings on record about pickleball."
  const template: Caption['template'] = noMeetings
    ? stateName
      ? [{ blank: 'place' }, ' has no meetings on record about ', { blank: 'topic' }, '.']
      : ['No meetings on record about ', { blank: 'topic' }, ' across ', { blank: 'place' }, ' yet.']
    : caption.template
  // The topic is always a control in the title (#1224), even when the conclusion's words don't name it.
  // #2240: "America’s ▾ meetings …": a possessive after the place goes inside the place control.
  const folded = foldPlacePossessive(withTopicBlank(template, topicWord))
  const titleTemplate = folded.template
  const placeWord = city && stateName ? `${cityName}, ${stateName}` : (stateName ?? 'America')
  const placeDisplay = placeWithPossessive(noMeetings ? placeWord : caption.place, folded.possessive)
  const subhead = noMeetings ? null : captionSubhead(caption, def.slug, scope)
  // The Overview says "where it came up" once (#1349): its headline. A subhead or lede that only restates it is dropped.
  // A rising headline (#2513) names a trend, so the topic's lede still says something under it.
  const lead = overviewLead(subhead, def.lede, caption.kind !== 'state_rising' || noMeetings)
  const basis = caption.basis
  // Close and the last screen's Done go home, keeping the scope (owner 2026-11-27: readers pick the next story there).
  const homeHref = storyCloseHref(def.slug, scopeQ)
  const labels = screens.map((s) => s.eyebrow)

  // --- each screen's words and figure -----------------------------------------------------------------------------------
  const loadingOr = (q: { isPending: boolean; isError: boolean }, what: string, ready: () => string) =>
    q.isPending ? `Loading ${what}…` : q.isError ? `The ${what} could not be loaded right now.` : ready()
  const verdict = counts ? positionVerdict(counts, HATES_MIN_MEETINGS[city ? 'city' : stateCode ? 'state' : 'national']) : null
  const where = city && stateName ? `in ${cityName}, ${stateName}` : stateName ? `in ${stateName}` : 'nationally'
  const whereHeading = city && stateName ? `in ${cityName}, ${stateName}` : stateName ? `in ${stateName}` : 'across America'
  const openScreen = (id: string) => {
    if (site) {
      const to = sectionOfScreen(site.site, id)
      const at = { stateCode: askedState, city: askedCity }
      navigate(to ? siteHref(def.slug, to.id, at) : storyHref(def.slug, askedState, new URLSearchParams({ ...(askedCity ? { city: askedCity } : {}), screen: id })))
      return
    }
    const i = screens.findIndex((x) => x.id === id)
    if (i >= 0) goTo(i)
  }

  // The map drills on its own (#2332, as #2304 on the home cards): `map_state` is the state the map shows, the story keeps its
  // scope, and that state's story is a separate link (MapDrillBar). No map click opens or narrows the story.
  const mapDrill = useMapDrill()
  const mapState = mapDrill.state ?? stateCode
  const mapOnly = mapDrill.state != null && mapDrill.state !== stateCode
  // Where a state or town on the map leads: a site's Map page keeps the reader on it, layer included.
  const mapSection = site ? sectionOfScreen(site.site, 'overview') : null
  const mapQuery: Record<string, string> = mapSection ? { section: mapSection.id, ...(mapSection.layer ? { layer: sp.get('layer') ?? mapSection.layer } : {}) } : { screen: 'overview' }
  const stateStoryHref = (code: string) => storyHref(def.slug, null, carryReading(new URLSearchParams({ state: code, ...mapQuery })))
  // "United States": a map drilled past the story steps back out; on a state story it widens the story, as on the home cards.
  const mapToCountry = () => (stateCode && !mapOnly ? applyPlace(null, null) : mapDrill.open(null))

  // The national box map; at state scope, the outline kept when no meeting there can be placed on a county (#1349).
  const statesMap = (
    <StoryStatesMap
      onMapState={mapDrill.open}
      siteLayer={def.slug === 'data-centers'}
      shelterLayer={def.slug === SHELTERS_SLUG}
      jobLayer={def.slug === JOBS_SLUG}
      cameraLayer={def.slug === 'license-plate-readers'}
      healthLayer={def.slug === HEALTH_SLUG}
      crashLayer={def.slug === TRAFFIC_SLUG}
      venueLayer={def.slug === ENTERTAINMENT_SLUG}
      stationKind={stationKindOf(def.slug)}
      byState={nationalCounts.data?.states ?? national.data?.states}
      quotes={quotes}
      highlight={stateCode}
      // A chosen state is drawn as that state, never the national map (#1316, owner 27 Nov 2026).
      zoom={stateCode ? { stateCode } : null}
      // The count the page's own caption facts give for the scope (#1760), so the map's title and the basis line agree.
      officialsTotal={facts?.disagreement_meetings ?? null}
      href={stateStoryHref}
      subject={subject}
      stance={stance}
      positionReading={positionReading}
      compareControl={compareControl}
      survey={reading.survey}
      readingNotes={readingNotes}
      stanceLoading={reading.loading}
      stanceUnit="meetings"
      positions={words}
    />
  )

  /** What a link to a wider place carries on a site page: the page that shows the screen, else the story's screen. */
  const siteQuery = (id: string) => {
    const to = site ? sectionOfScreen(site.site, id) : null
    return to ? `section=${to.id}` : undefined
  }

  /** The screen's box strip (#1415): real counts from the data the screen already loaded, never shown while it loads. */
  const boxesFor = (id: TopicScreenId): ReactNode => {
    switch (id) {
      case 'upcoming':
        return upcoming.data ? <UpcomingBoxes data={upcoming.data} scopeLabel={label} /> : null
      case 'nonprofits':
        return <ScreenBoxes spec={nonprofitsBoxes(nonprofits.data, label)} />
      case 'bills':
        return <ScreenBoxes spec={billsBoxes(legislation.data, stateLabel, stateCode)} />
      case 'actions': {
        const w = actionLabels(def.slug)
        return <ScreenBoxes spec={actionsBoxes(localActions.data, { advanced: w.advanced, blocked: w.blocked }, stateLabel)} />
      }
      case 'said':
        return <ScreenBoxes spec={saidBoxes(meetings.data?.pages[0]?.position_counts, label)} />
      case 'decided':
        return <ScreenBoxes spec={decidedBoxes(decisions.data, label)} />
      case 'companies':
        return companies.data ? <ScreenBoxes spec={recapBoxes([{ key: 'companies', label: named.length === 1 ? 'Company named' : 'Companies named', count: named.length }], stateLabel)} /> : null
      case 'recap':
        return (
          <ScreenBoxes
            spec={recapBoxes(
              [
                { key: 'meetings', label: meetingCount === 1 ? 'Meeting' : 'Meetings', count: captionQ.isSuccess ? meetingCount : null },
                { key: 'decisions', label: decisions.data?.total === 1 ? 'Decision' : 'Decisions', count: decisions.isSuccess ? decisions.data.total : null },
                { key: 'companies', label: 'Companies named', count: def.companiesPath && companies.isSuccess ? named.length : null },
              ],
              label,
            )}
          />
        )
      default:
        return null
    }
  }

  const screen = (id: TopicScreenId): { headline: string; context: ReactNode; right: ReactNode; lead?: ReactNode } => {
    switch (id) {
      case 'overview':
        return {
          // Never the header title again (owner 2026-11-26): the Overview says what the map shows.
          // A chosen place is the story's place (#1316, #1186): the headline names it, never "state by state".
          headline: city && stateName
            ? `Where ${topicWord} came up in ${cityName}, ${stateName}.`
            : stateName
              ? `Where ${topicWord} came up in ${stateName}.`
              : `Where ${topicWord} came up, state by state.`,
          context: basis ?? COUNTED_LINE,
          // The opening's subhead, lede and notes (#1282) sit in the left column under the headline: Overview is screen 1.
          lead: (
            <div className="stance-overview-lead">
              {lead.subhead && <p className="stance-title-subhead">{lead.subhead}</p>}
              {lead.lede && <p className="stance-title-subhead topic-story-lede">{lead.lede}</p>}
              {!captionQ.isPending && !COUNTED_FROM.test(basis ?? '') && basis != null && <p className="stance-note">{COUNTED_LINE}</p>}
              {/* #3578: follow the topic for alerts when it is on an agenda in a place the reader follows. */}
              <div className="mt-3">
                <FollowTargetButton targetType="topic" targetId={def.slug} name={def.subject} showCount={false} compact />
              </div>
            </div>
          ),
          right: (
            <>
              {v4 && <ReadingScope status={statusLine} />}
{nationalCounts.isError && national.isError ? (
                <p className="stance-nodata" role="status">
                  The map could not be loaded right now.
                </p>
              ) : mapState ? (
                // A chosen state (#1349): its counties with a ring for each town where the topic came up, like the Data
                // Center Story. The state outline is kept only when none of its meetings can be placed. #2332: also when only
                // the map was drilled, with that state's story a link.
                <>
                {mapOnly && <MapDrillBar stateCode={mapState} onCountry={mapToCountry} storyHref={stateStoryHref(mapState)} />}
                {reading.survey ? (
                  <SurveyMap data={reading.survey} stateCode={mapState} controls={compareControl} labelledBy="story-h-overview" />
                ) : (
                <TopicCountyMap
                  topicId={def.topicId}
                  topicSlug={def.slug}
                  side={side}
                  compare={compare}
                  neutral={choice.neutral}
                  compareControl={compareControl}
                  readingNotes={readingNotes}
                  proposition={propositionParam}
                  question={reading.propositionLabel}
                  stateCode={mapState}
                  scopeCity={mapOnly ? null : (city ?? cityAsked)}
                  scopeLabel={mapOnly ? (STATE_CODE_TO_NAME[mapState] ?? mapState) : stateLabel}
                  subject={topicWord}
                  positions={words}
                  passages={mapOnly ? undefined : mapPassages}
                  labelledBy="story-h-overview"
                  onPickState={(code) => (code ? mapDrill.open(code) : mapToCountry())}
                  // #1978 (owner: "like data explorer"): a county click lists the county's meetings on the topic, as on the
                  // Data Center Story; its towns are buttons that open the town's story (pushed, so Back returns, as #1959 did).
                  // #2332: only on the story's own state; a ring click opens the list, never the story.
                  onTown={mapOnly ? undefined : (c) => {
                    const p = carryReading(new URLSearchParams({ state: mapState, ...mapQuery }))
                    if (c) p.set('city', c)
                    navigate(storyHref(def.slug, null, p))
                  }}
                  fallback={statesMap}
                />
                )}
                </>
              ) : (
                statesMap
              )}
              {!mapState && !reading.survey && <p className="stance-note">Drawn by state: click a state to see its counties.</p>}
              {!site && <NewsBlock topic={def.slug} stateCode={stateCode} city={city} scopeLabel={label} />}
            </>
          ),
        }
      case 'moving':
        return {
          headline: loadingOr(moving, 'places', () => movingHeadline(moving.data, topicWord, stateName ?? null)),
          context: `The places where it came up at a meeting in the last weeks, strongest first: where a body acted on it, where the public spoke on both sides, then where it is on an agenda. Each links the meeting it rests on.${city && stateName ? ` Places are listed for the whole state, so this shows ${stateName}.` : ''}`,
          right: <MovingPanel topic={def.slug} stateCode={stateCode} scopeLabel={stateLabel} subject={subject} />,
        }
      case 'upcoming':
        return {
          headline: loadingOr(upcoming, 'upcoming list', () => upcomingHeadline(upcoming.data, topicWord, label)),
          context:
            'Scheduled meetings and public hearings from today on, with the agenda, livestream or notice to take part, and the state bills still open. Nothing here is estimated.',
          right: (
            <UpcomingPanel
              topic={def.slug}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={subject}
              basePath={`/stories/${def.slug}`}
              widerQuery={siteQuery('upcoming')}
            />
          ),
        }
      case 'conferences':
        return {
          headline: loadingOr(conferences, 'conferences', () => conferencesHeadline(conferences.data, stateName ?? null)),
          context: `National and state conferences on homelessness and housing, where people working on it meet. Each links its organizer; the list is read daily from CoC Alliance.${stateName ? ` National conferences are kept in a state's view.` : ''}`,
          right: (
            <Suspense fallback={<p className="sc-note" role="status">Loading conferences…</p>}>
              <ConferencesPanel topic={def.slug} stateCode={stateCode} scopeLabel={stateLabel} />
            </Suspense>
          ),
        }
      case 'groups':
        return {
          headline: 'Local groups organizing against Flock cameras',
          context: `Independent groups that organize against Flock cameras, listed by DeFlock. ${LOCAL_GROUPS_SIDE_NOTE} Each name links to the group's own page. The groups are not affiliated with DeFlock or with us.`,
          right: <LocalGroupsPanel topic={def.slug} stateCode={stateCode} city={groupsCity} />,
        }
      case 'nonprofits':
        return {
          headline: loadingOr(nonprofits, 'nonprofits', () => nonprofitsHeadline(nonprofits.data, topicWord, label)),
          context:
            'Nonprofits tied to the topic by the record: named in a meeting on it, a 990 mission or name that names it, or an IRS category in its field. Strongest evidence first, from IRS and Form 990 filings.',
          right: (
            <NonprofitsPanel
              topic={def.slug}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={subject}
              basePath={`/stories/${def.slug}`}
              widerQuery={siteQuery('nonprofits')}
            />
          ),
        }
      case 'outcomes': {
        const w = actionLabels(def.slug)
        // #2644: the Meetings figure is the caption facts' count, the same one as the map.
        const chainMeetings: ChainMeetings | undefined = captionQ.isPending
          ? undefined
          : captionQ.isError
            ? { status: 'error' }
            : { status: 'ready', count: captionQ.data?.meetings ?? null }
        const headline =
          captionQ.isPending || outcomes.isPending
            ? 'Loading outcomes…'
            : outcomes.isError
              ? 'The outcomes could not be loaded right now.'
              : outcomesHeadline(outcomes.data, topicWord, label, chainMeetings)
        return {
          headline,
          context:
            'From the meetings where it came up to what the public said, what local bodies did, the state bills and what is next. Tap a step to see its records.',
          right: (
            <OutcomesChain
              topic={def.slug}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={subject}
              actionWords={{ advanced: w.advanced, blocked: w.blocked }}
              dataCenterStory={false}
              meetingsPending={captionQ.isPending}
              countedMeetings={chainMeetings}
              onOpenScreen={openScreen}
            />
          ),
        }
      }
      case 'timeline':
        return {
          headline: `How often ${topicWord} came up ${whereHeading}, year by year.`,
          context: loadingOr(
            captionQ,
            'meeting counts',
            () => `${meetingsWord(meetingCount)} on record whose transcript mentions the topic, per year, and how the latest period compares with the one before.${city && stateName ? ` Period comparison is counted by state, so it shows ${stateName}.` : ''}`,
          ),
          right: (
            <div className="topic-story-charts">
              <TimelineChart topic={def.slug} stateCode={stateCode ?? undefined} city={city} scopeLabel={label} subject={subject} idBase={`topic-${def.slug}`} />
              <HeatYearBoxes topic={def.slug} stateCode={stateCode ?? undefined} city={city} scopeLabel={label} subject={subject} />
              <DumbbellChart topic={def.slug} stateCode={stateCode ?? undefined} scopeLabel={stateLabel} subject={subject} idBase={`topic-${def.slug}`} />
            </div>
          ),
        }
      case 'positions': {
        const spoke = counts ? spokeOf(counts) : 0
        // #2161: the words name the group whose counts these are (utils/positionsScreen).
        const who = whoOf(facts)
        const screen = {
          who,
          verdict: counts ? verdict : null,
          spoke,
          topicWord,
          where,
          placeWord,
          scopeIntro: city && stateName ? `In ${cityName}, ${stateName}` : stateName ? `In ${stateName}` : 'Across America',
          againstVerb: words.againstVerb,
          forVerb: words.forVerb,
        }
        const h = loadingOr(captionQ, 'who spoke', () => positionsHeadline(screen))
        return {
          headline: h,
          context: positionsContext(screen),
          right: counts ? (
            <>
              <TopicPositionsBreakdown
                counts={counts}
                words={words}
                scopeLabel={label}
                labelledBy="story-h-positions"
                who={who}
                drill={{ topic: def.slug, side, proposition: propositionParam ?? null, scope: { stateCode: stateCode ?? undefined, city } }}
              />
              {/* Topics read with their own five positions (water fluoridation) also show them in full (#1274). */}
              <PositionBreakdown topic={def.slug} stateCode={stateCode ?? undefined} scopeLabel={stateLabel} subject={subject} fiveOnly proposition={propositionParam} />
            </>
          ) : null,
        }
      }
      case 'bills': {
        const L = legislation.data
        const all = L ? shadeStates(L.summary, { sinceYear: null, category: null }) : []
        const here = stateCode ? all.find((x) => x.state_code === stateCode) : undefined
        const enacted = L?.status_counts.enacted ?? 0
        const span = L ? yearSpan(L.summary) : null
        return {
          headline: loadingOr(legislation, 'state bills', () =>
            stateCode
              ? here
                ? `${stateName}'s legislature has taken up ${topicWord}: the furthest a bill got is ${STATUS_LABEL[here.status].toLowerCase()}.`
                : `${stateName}'s legislature has no bill on ${topicWord} in our record; ${fmt(all.length)} other states do.`
              : `${fmt(all.length)} statehouses have taken up ${topicWord}${span ? ` since ${span[0]}` : ''}.`,
          ),
          context: L
            ? `${fmt(L.total_bills)} state ${L.total_bills === 1 ? 'bill' : 'bills'} in our copy of OpenStates${enacted ? `, ${fmt(enacted)} enacted` : ''}. Each state is coloured by the furthest any of its bills got; choose one to see its bills.${city && stateName ? ` State bills are tracked by state, so this shows ${stateName}.` : ''}`
            : `State bills in our copy of OpenStates.${city && stateName ? ` State bills are tracked by state, so this shows ${stateName}.` : ''}`,
          right: <LegislationMap topic={def.slug} stateCode={stateCode ?? undefined} scopeLabel={stateLabel} subject={subject} />,
        }
      }
      case 'ballot':
        return {
          headline: loadingOr(ballot, 'ballot measures', () => ballotHeadline(ballot.data, topicWord, stateName ?? null)),
          context: `How voters decided statewide measures on it, from the NCSL Statewide Ballot Measures Database. A separate signal from the meetings: a few speakers and a whole electorate are not the same evidence, so the meeting map keeps its own colours.${city && stateName ? ` Ballot measures are statewide, so this shows ${stateName}.` : ''}`,
          right: <BallotMeasuresPanel topic={def.slug} stateCode={stateCode} scopeLabel={stateLabel} subject={subject} />,
        }
      case 'actions': {
        const A = localActions.data
        const w = actionLabels(def.slug)
        return {
          headline: loadingOr(localActions, 'votes', () =>
            A
              ? `${stateName ? `In ${stateName}` : 'Across America'}, local bodies ${w.advanced.charAt(0).toLowerCase()}${w.advanced.slice(1)} in ${meetingsWord(A.totals.advanced)} and ${w.blocked.charAt(0).toLowerCase()}${w.blocked.slice(1)} in ${fmt(A.totals.blocked)}.`
              : '',
          ),
          context: A
            ? `${meetingsWord(A.total)} where a council or board acted on it, ${fmt(A.totals.tabled_or_deferred)} of them put off, as an AI read the transcript.${city && stateName ? ` Local votes are counted by state, so this shows ${stateName}.` : ''}`
            : `Meetings where a council or board acted on it, as an AI read the transcript.${city && stateName ? ` Local votes are counted by state, so this shows ${stateName}.` : ''}`,
          right: <LocalActionsTracker topic={def.slug} stateCode={stateCode ?? undefined} scopeLabel={stateLabel} subject={subject} />,
        }
      }
      case 'companies':
        return {
          headline: loadingOr(
            companies,
            'companies',
            () => `The platforms named in ${stateName ? `${stateName}'s` : 'these'} meetings and decisions.`,
          ),
          context: companies.data
            ? `${fmt(named.length)} ${named.length === 1 ? 'company' : 'companies'} named in the record, counted from it.${city && stateName ? ` Platform counts are tracked by state, so this shows ${stateName}.` : ''}`
            : `Counted from the record.${city && stateName ? ` Platform counts are tracked by state, so this shows ${stateName}.` : ''}`,
          right: companies.data ? (
            <ul className="topic-story-list">
              {named.map((c) => {
                const brands = c.aliases.filter((a) => a !== c.company_name && !a.includes(','))
                return (
                  <li key={c.master_org_id} className="topic-story-item">
                    <p className="topic-story-item-title">
                      <Link to={`/organizations/${encodeURIComponent(c.master_org_id)}`}>{c.company_name}</Link>
                    </p>
                    {brands.length > 0 && <p className="topic-story-item-meta">{brands.join(', ')}</p>}
                      <p className="topic-story-item-body">
                        <Link to={`/search?q=${encodeURIComponent(companySearchTerm(c.company_name, c.newest?.evidence))}&sort=date_desc${stateCode ? `&state=${stateCode}` : ''}`}>
                          {meetingsWord(c.meetings)}
                        </Link>
                        {' · '}
                        {fmt(c.decisions)} {c.decisions === 1 ? 'decision' : 'decisions'}
                      </p>
                    {c.newest?.evidence && (
                      <blockquote className="topic-story-quote">
                        “{highlightSnippet(c.newest.evidence)}”
                        <footer>
                          {[c.newest.jurisdiction_name, c.newest.state_code].filter(Boolean).join(', ')}
                          {fmtDate(c.newest.date) ? ` · ${fmtDate(c.newest.date)}` : ''}
                          {c.newest.url && (
                            <>
                              {' · '}
                              {c.newest.url.startsWith('/') ? (
                                <Link to={c.newest.url}>Open</Link>
                              ) : (
                                <a href={c.newest.url} target="_blank" rel="noopener noreferrer">
                                  Watch ↗
                                </a>
                              )}
                            </>
                          )}
                        </footer>
                      </blockquote>
                    )}
                  </li>
                )
              })}
            </ul>
          ) : null,
        }
      case 'said': {
        const firstPage = meetings.data?.pages[0]
        const summary = saidSummary(def.slug, total, firstPage?.position_counts)
        const firstPassing = items.findIndex((m) => m.in_passing)
        return {
          headline: loadingOr(meetings, 'meetings', () => `What was said about ${topicWord} ${whereHeading}.`),
          context: `${total ? `${meetingsWord(total)}, those where the public took a position or a speaker is named first. ` : ''}Passages are quoted from the transcript; a position is the meeting's, as an AI read it, never the speaker's.`,
          right: (
            <>
              {summary && (
                <p className="topic-story-summary" data-testid="said-summary">
                  {summary}
                </p>
              )}
              <ul className="topic-story-list">
                {(firstPassing < 0 ? items : items.slice(0, firstPassing)).map((m) => (
                  <SaidQuoteCard key={m.video_id} m={m} slug={def.slug} />
                ))}
              </ul>
              {firstPassing >= 0 && (
                <>
                  <h3 className="topic-story-subhead" data-testid="said-in-passing">
                    Mentioned in passing
                    {firstPage?.position_counts ? ` · ${meetingsWord(firstPage.position_counts.in_passing)}` : ''}
                  </h3>
                  <p className="stance-note">No public position, vote or named speaker on record for these meetings.</p>
                  <ul className="topic-story-list">
                    {items.slice(firstPassing).map((m) => (
                      <SaidQuoteCard key={m.video_id} m={m} slug={def.slug} />
                    ))}
                  </ul>
                </>
              )}
              {meetings.hasNextPage && (
                <button type="button" onClick={() => meetings.fetchNextPage()} {...busyProps(meetings.isFetchingNextPage, 'folio-btn')}>
                  Show more meetings
                </button>
              )}
            </>
          ),
        }
      }
      case 'decided': {
        const d = decisions.data
        const onTopic = [...(d?.on_topic ?? []), ...(moreDecisions.data?.pages.flatMap((p) => p.on_topic) ?? [])]
        return {
          headline: loadingOr(decisions, 'decisions', () => `What was decided on ${topicWord} ${whereHeading}.`),
          context: d
            ? decisionsSummary(d.on_topic_total, d.in_passing_total, topicWord, 'it')
            : 'Decisions on the topic, newest first.',
          right: d ? (
            <>
              <DecisionPanel
                heading={`Decisions on ${topicWord}`}
                total={d.on_topic_total}
                items={onTopic}
                testId="decisions-on-topic"
                lead={`${fmt(d.on_topic_total)} ${d.on_topic_total === 1 ? 'decision' : 'decisions'} ${where}.`}
                open
                footer={
                  onTopic.length < d.on_topic_total && (
                  <>
                    <button type="button" onClick={() => moreDecisions.fetchNextPage()} {...busyProps(moreDecisions.isFetching, 'folio-btn')}>
                      Show more decisions
                    </button>
                    {moreDecisions.isError && !moreDecisions.isFetching && <p className="topic-story-item-meta" role="alert">More decisions could not be loaded right now.</p>}
                  </>
                  )
                }
              />
              <DecisionPanel
                heading={`Mentioned in passing · ${fmt(d.in_passing_total)}`}
                total={d.in_passing_total}
                items={d.in_passing}
                testId="decisions-in-passing"
                lead={`${fmt(d.in_passing_total)} ${d.in_passing_total === 1 ? 'decision only mentions' : 'decisions only mention'} it in passing ${where}.`}
              />
              <div>
                <p className="topic-story-item-meta">
                  How we count these <HowCalculated caption={{ basis: DECISIONS_BASIS }} />
                </p>
                <NeutralLineNote className="topic-story-item-meta" />
              </div>
            </>
          ) : null,
        }
      }
      case 'next-steps':
        return {
          headline: 'What you can do next',
          context: 'Meetings you can attend, the nonprofits on record, and a way to find your own town. Every line is from a real record; where we have none, it says so.',
          right: (
            <>
              <NextStepsPanel topic={def.slug} stateCode={site ? sitePlaceState : stateCode} city={site ? sitePlaceCity : city} scopeLabel={site ? askedLabel : label} subject={subject} basePath={`/stories/${def.slug}`} />
              {/* #2375: the health story ends with the 3 nearest health centers to the reader's ZIP, to call and book. */}
              {def.slug === HEALTH_SLUG && (
                <div className="sc-block np ns">
                  <BookHealthAppointment />
                </div>
              )}
            </>
          ),
        }
      case 'recap': {
        const parts = [
          captionQ.isSuccess ? meetingsWord(meetingCount) : null,
          decisions.isSuccess ? `${fmt(decisions.data.total)} ${decisions.data.total === 1 ? 'decision' : 'decisions'}` : null,
          def.companiesPath && companies.isSuccess ? `${fmt(named.length)} ${named.length === 1 ? 'company' : 'companies'} named` : null,
        ].filter((x): x is string => x != null)
        return {
          headline: `That's the record on ${topicWord} ${whereHeading}.`,
          context: parts.length ? `${parts.join(', ')}, from local meeting recordings and transcripts.` : COUNTED_LINE,
          right: (
            <ul className="topic-story-onward">
              {(decisions.data?.total ?? 0) > 0 && (
                <li>
                  <button type="button" className="topic-story-link" onClick={() => openScreen('decided')}>
                    Every decision on {topicWord} →
                  </button>
                </li>
              )}
              <li>
                <Link to={`/browse-topics${scopeQ}`}>Browse every topic{city && stateName ? ` in ${cityName}, ${stateName}` : stateName ? ` in ${stateName}` : ''} →</Link>
              </li>
              <li>
                <Link to={`/stories${scopeQ}`}>All data stories →</Link>
              </li>
            </ul>
          ),
        }
      }
    }
  }

  // What Share sends and the tab says (#1938): the current screen's own heading and facts line, else the title sentence as
  // plain text and the real basis line (the Overview always speaks with the title).
  const activeId = site ? undefined : screens[active]?.id
  const cur = activeId ? screen(activeId) : null
  const shareCopy = composeShareCopy({
    ...screenShareParts({ overview: !activeId || activeId === 'overview', heading: cur?.headline, context: cur?.context }),
    headline: titleTemplate.map((p) => (typeof p === 'string' ? p : p.blank === 'place' ? placeDisplay : topicWord)).join(''),
    topic: topicWord,
    placeLabel: sharePlaceLabel(stateName, cityName),
    facts: [noMeetings ? null : basis],
  })
  useExactDocumentTitle(shareCopy.title)

  if (site) {
    const emptyLine = (id: TopicScreenId) => availability[id] === 'empty' || availability[id] === 'absent'
    return (
      <TopicSitePage
        active={site}
        asked={{ stateCode: askedState, city: askedCity }}
        counted={{ stateCode, city, label }}
        stepped={placeScope.resolved}
        headline={
          captionQ.isPending ? null : (
            <>
              {titleTemplate.map((p) => (typeof p === 'string' ? p : p.blank === 'place' ? placeDisplay : topicWord)).join('')}
              {!noMeetings && <> <HowCalculated caption={caption} /></>}
            </>
          )
        }
        lead={screen('overview').lead}
        lineOf={(id) => {
          const k = id as TopicScreenId
          if (availability[k] === 'loading' || availability[k] === 'error') return null
          return emptyLine(k) ? NOTHING_YET : screen(k).headline
        }}
        share={shareCopy}
        placeOpen={placeOpen}
        onPlaceOpenChange={setPlaceOpen}
        onApply={applyPlace}
        store={siteStore}
        panels={(site.section?.screens ?? []).map((id, i) => {
          const k = id as TopicScreenId
          const v = screen(k)
          const none = emptyLine(k)
          const eyebrow = TOPIC_STORY_SCREENS.find((s) => s.id === k)?.eyebrow ?? ''
          return (
            <StoryScreenFrame
              key={k}
              id={k}
              index={i}
              active
              eyebrow={eyebrow}
              headline={none ? `${eyebrow}: nothing on record ${where} yet.` : v.headline}
              context={none ? 'We show this once a record we hold has it.' : v.context}
              nextLabel={null}
              onNext={() => {}}
              boxes={none ? null : boxesFor(k)}
              right={none ? null : v.right}
            />
          )
        })}
      />
    )
  }

  return (
    <div
      className="folio stance-game stance-story topic-story"
      style={HOUSE_STYLE}
      ref={rootRef}
      data-mode={mode}
      data-fade={reduced ? '' : undefined}
      data-sbar={wide ? undefined : ''}
    >
      {/* The story's bar, shared with the Data Center Story (#1234, owner 2026-11-27): the title sentence (its place blank is
          the only place control), the screen's word, Close (×) at the top right and, on a wide screen, the segments. */}
      <ScopeBar
        backTo={homeHref}
        backLabel="Close"
        note={
          placeScope.resolved.reason ? (
            // Why the story shows a wider place than the one asked (#1285); the URL keeps the reader's choice.
            <ScopeNote short={placeScope.resolved.short ?? placeScope.resolved.reason} full={placeScope.resolved.reason} level={placeScope.resolved.level} />
          ) : undefined
        }
        close={<StoryClose to={homeHref} escape={!placeOpen} />}
        title={def.title}
        shareTitle={shareCopy.title}
        shareText={shareCopy.text}
        label={label}
        heading={
          <SentenceHeading
            template={titleTemplate}
            blanks={[
              {
                id: 'place',
                label: 'Place',
                value: stateCode ?? '',
                display: placeDisplay,
                options: [],
                onChange: () => {},
                control: (
                  <PlaceControl
                    variant="blank"
                    display={placeDisplay}
                    stateCode={stateCode ?? undefined}
                    city={city}
                    open={placeOpen}
                    onOpenChange={setPlaceOpen}
                    onApply={applyPlace}
                  />
                ),
              },
              {
                id: 'topic',
                label: 'Topic',
                value: def.slug,
                display: topicWord,
                // Every live story, the same list as the Data Center Story's (#1224); choosing one opens it on its Overview,
                // keeping the place.
                options: storyTopicOptions(live, def.slug, topicWord),
                onChange: (v) => {
                  if (rootRef.current) {
                    boxFlight.launch({ source: rootRef.current, targetSelector: '.stance-story [data-live], .stance-story [data-panel="0"]' })
                  }
                  navigate(storyStartHref(v, scopeQ))
                },
              },
            ]}
            after={noMeetings ? undefined : <HowCalculated caption={caption} />}
          />
        }
        stateCode={stateCode ?? undefined}
        stateName={stateName}
        city={city}
        current={screens[active]?.eyebrow ?? ''}
        shortcuts={<StoryShortcuts screens={screens} active={active} onJump={goTo} stateCode={stateCode} city={city} onApply={applyPlace} onAskPlace={() => setPlaceOpen(true)} />}
        progress={wide ? <ProgressPips count={n} active={active} labels={labels} onJump={goTo} /> : undefined}
        placeOpen={placeOpen}
        onPlaceOpenChange={setPlaceOpen}
        onApply={applyPlace}
      />
      <p className="folio-sr-only" aria-live="polite">
        {screens[active] ? `${screens[active]!.eyebrow}, ${active + 1} of ${n}.` : ''}
      </p>
      <div className="stance-body">
        {/* Wide screens: keyed by which screens are in the story, because the pinned layout moves screens into its own
            wrappers. A phone keeps the list and removes a dropped screen (see DataStory, #1731). */}
        <div className="stance-acts" key={actsKey(mode, keepKey)}>
          {screens.map((s, i) => {
            const v = screen(s.id)
            return (
              <StoryScreenFrame
                key={s.id}
                id={s.id}
                index={i}
                active={active === i}
                eyebrow={s.eyebrow}
                headline={v.headline}
                context={v.context}
                // The one Next is fixed at the bottom right (StoryNextButton); each screen keeps only its Back inline.
                nextLabel={null}
                onNext={() => goTo(i + 1)}
                onPrev={i > 0 ? () => goTo(i - 1) : undefined}
                boxes={boxesFor(s.id)}
                right={v.right}
                glance={!wide && s.id === 'overview'}
              >
                {!wide && s.id === 'overview' && v.lead ? (
                  // Phones (#1380): the map fills the screen; the subhead and notes stay one tap away, never dropped.
                  <details className="stance-glance-about">
                    <summary>About this map</summary>
                    {v.lead}
                  </details>
                ) : (
                  v.lead
                )}
              </StoryScreenFrame>
            )
          })}
        </div>
      </div>
      {/* The one way forward (#1234, owner 2026-11-27): a green Next fixed at the bottom right on every screen. Cover: starts
          the story; a screen: the next screen; the last screen: a quiet Done that closes the story. */}
      {active < n - 1 ? (
        <StoryNextButton label="Next" ariaLabel={`Next: ${screens[active + 1]?.eyebrow ?? ''}`.replace(/: $/, '')} onClick={() => goTo(Math.min(activeRef.current + 1, n - 1))} />
      ) : (
        <StoryNextButton
          label="Done"
          ariaLabel="Done: close the story"
          href={homeHref}
          quiet
        />
      )}
      {/* Phones: the bottom bar keeps Back and the progress dots; Next is the fixed button above, at its right end. */}
      {!wide && (
        <StoryBottomBar
          active={active}
          count={n}
          labels={labels}
          onJump={goTo}
          nextLabel={null}
          onNext={() => goTo(Math.min(activeRef.current + 1, n - 1))}
          withNext={false}
          prevLabel={active > 0 ? (screens[active - 1]?.eyebrow ?? null) : null}
          onPrev={() => goTo(Math.max(activeRef.current - 1, 0))}
          storyHref={homeHref}
          storyLabel="Done"
          storyIsNext={false}
        />
      )}
      <p className="stance-keys">Keys: → or PageDown next · ← or PageUp back · Home and End jump to the ends · on a phone, swipe left or right</p>
    </div>
  )
}
