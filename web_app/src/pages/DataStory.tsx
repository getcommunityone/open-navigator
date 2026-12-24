import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import BasisLine from '../components/stance/BasisLine'
import { questionPositions, topicPositions } from '../utils/topicPositions'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useStorySearchParams } from '../hooks/useStorySearchParams'
import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import '../styles/folio.css'
import '../styles/stance.css'
import { errorStatus, fetchChoiceResults, fetchStancePack, postStanceChoice, type ChoiceMoment, type ChoiceResults } from '../api/stance'
import StoryNextButton from '../components/stance/StoryNextButton'
import PlaceControl from '../components/stance/PlaceControl'
import ScopeBar from '../components/stance/ScopeBar'
import StorySoundToggle from '../components/stance/StorySoundToggle'
import ScopeNote from '../components/stance/ScopeNote'
import SentenceHeading from '../components/stance/SentenceHeading'
import HowCalculated from '../components/stance/HowCalculated'
import StoryScreenView from '../components/stance/StoryScreenView'
import { useScopeCityLabel } from '../components/stance/TimelineChart'
import StoryScreenFrame from '../components/stance/StoryScreenFrame'
import { recordFor } from '../utils/recordNames'
import UpcomingPanel from '../components/stance/UpcomingPanel'
import NextStepsPanel from '../components/stance/NextStepsPanel'
import ScreenBoxes from '../components/stance/ScreenBoxes'
import UpcomingBoxes from '../components/stance/UpcomingBoxes'
import { nonprofitsBoxes, sitesTimelineBoxes } from '../utils/screenBoxes'
import NewsBlock from '../components/stance/NewsBlock'
import NonprofitsPanel from '../components/stance/NonprofitsPanel'
import { useTopicOrganizations } from '../hooks/useTopicOrganizations'
import { nonprofitsHeadline } from '../utils/topicOrganizations'
import CoverageLine from '../components/stance/CoverageLine'
import SitesTimelinePanel from '../components/stance/SitesTimelinePanel'
import { fetchSitesTimeline } from '../api/sitesTimeline'
import { restingCounts, timelineHeadline } from '../utils/siteTimeline'
import { useTopicUpcoming } from '../hooks/useTopicUpcoming'
import { upcomingHeadline } from '../utils/topicUpcoming'
import OutcomesChain from '../components/stance/OutcomesChain'
import { useTopicOutcomes } from '../hooks/useTopicOutcomes'
import { outcomesHeadline, type ChainMeetings } from '../utils/topicOutcomes'
import { StoryBottomBar } from '../components/stance/StoryProgress'
import StoryShortcuts, { useStoryEvents } from '../components/stance/StoryShortcuts'
import StoryClose from '../components/stance/StoryClose'
import { useBoxFlight } from '../components/stance/BoxFlightProvider'
import { ALL_SCREENS, ActiveScreenContext, MemoPanel, createActiveScreenStore } from '../components/stance/ActiveScreen'
import { useStoryBoxTransition } from '../components/stance/useStoryBoxTransition'
import { useStoryStatements } from '../components/stance/useStoryStatements'
import { QuestionScreen, VerdictScreen, type VoteState } from '../components/stance/StoryVoteScreens'
import { useStoryScreens } from '../components/stance/useStoryScreens'
import { useMediaQuery } from '../hooks/useMediaQuery'
import { useSettledScreens } from '../hooks/useSettledScreens'
import { actsKey } from '../components/stance/useActs'
import { useStoryData } from '../components/stance/useStoryData'
import { useIdleNudge } from '../hooks/useIdleNudge'
import { usePrefersReducedMotion } from '../hooks/usePrefersReducedMotion'
import { STATE_CODES } from '../lib/usStates'
import {
  chartScopeLabel,
  contextSourceFor,
  meetingsDrillTopic,
  screenText,
  scopeQuery,
  storyPlaceDisplay,
  storyScopeLabel,
  type StoryScope,
  STORIES,
} from '../utils/dataStory'
import { dataCenterStoryPlan, type LoadState } from '../utils/storyScreenOmit'
import { failedParts, showFailureNotice } from '../utils/storyLoadFailures'
import StoryFailureNotice from '../components/stance/StoryFailureNotice'
import { fetchDataCenterPositions, type DataCenterPositionsResponse } from '../api/dataCenters'
import { splitHeroPoints, storyHeroPoints, type HeroRead } from '../utils/heroPoints'
import { placeLoadingText } from '../utils/placePhase'
import { fetchTopicCaptionFacts, type TopicCaptionFacts } from '../api/topics'
import { useTopicReading } from '../hooks/useTopicReading'
import { DEFAULT_SIDE } from '../components/home/readingKey'
import PositionsSummary from '../components/stance/PositionsSummary'
import { disagreementLine, recordedEvidence } from '../utils/stanceEvidence'
import { composeShareCopy, screenShareParts, sharePlaceLabel } from '../utils/storyShareCopy'
import { useExactDocumentTitle } from '../utils/useDocumentTitle'
import { captionSubhead, captionText, pickCaption, whoOf, withTopicBlank } from '../utils/storyCaption'
import '../styles/story-actions.css'
import { HOUSE_STYLE } from '../utils/houseTheme'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import PageSkeleton from '../components/loading/PageSkeleton'
import InlineSkeleton from '../components/loading/InlineSkeleton'
import { NUDGE_ENTRANCE_MS } from '../utils/idleNudge'
import { SOUND_EVENT, createSoundBoard } from '../utils/stanceSound'
import { getStancePlayerId } from '../utils/stancePlayer'
import { nextStoryLink, storyCloseHref, storyStartHref, storyTopicOptions } from '../utils/storyNav'
import { optionLabel } from '../utils/storyQuestion'
import { useStoryScope, type StoryScopeState } from '../hooks/useStoryScope'
import { useTopicStories } from '../hooks/useTopicStories'
import { foldPlacePossessive, placeWithPossessive, scopePlaceName, splitCaptionAtPlace, splitTextAtPlace } from '../utils/captionPlace'
import { MAP_COUNTY_PARAM, MAP_STATE_PARAM } from '../utils/mapDrill'
import FollowTargetButton from '../components/FollowTargetButton'
import TopicSiteFrame, { TopicSiteTiles } from '../components/topic-site/TopicSiteFrame'
import { TopicSiteTown, TopicSiteWhoDecides } from '../components/topic-site/TopicSiteTown'
import { useSavedLocation } from '../contexts/LocationContext'
import { placeToScope } from '../utils/placeScope'
import { sectionOfScreen, siteHref, type ActiveSite } from '../topicSites/topicSites'


/** A site page has no story screens to page through (#5254). One array, so nothing sets itself up again on each render. */
const NO_SCREENS: { id: string }[] = []

/** How long a first answer stays on screen, locked, before the story moves on. */
const ANSWER_HOLD_MS = 700

/**
 * The data story at `/stories/:storyId`. It opens on an overview of the record, shows who spoke up and the rest one screen
 * at a time, and closes on the topic question after that context (#950 / #915). Screens are pinned and driven by the scroll
 * on a wide screen and snap one per swipe on a phone (see `useActs`). Under reduced motion (which a phone's battery saver
 * also turns on) the story keeps one screen at a time on every width and each screen cross-fades in: opacity only, nothing
 * slides, scales or loops (#930).
 */
export default function DataStory({ site = null }: { /** #5254: a page of the topic's own site, instead of the story. */ site?: ActiveSite | null }) {
  const { storyId = 'data-centers' } = useParams()
  const story = STORIES[storyId]
  const [sp] = useStorySearchParams()
  const rawState = (sp.get('state') ?? '').trim().toUpperCase()
  const askedState = STATE_CODES.includes(rawState) ? rawState : undefined
  const askedCity = askedState ? (sp.get('city') ?? '').trim() || null : null
  const askedCounty = askedState ? (sp.get('county') ?? '').trim() || null : null
  const asked = useStoryScope(storyId, story?.topic ?? storyId, askedState, askedCity, true, askedCounty)
  // #1564: the story's data is fetched for the level it speaks for, so it waits until that level is known. Starting at the
  // place asked and then stepping up fetched every screen twice (a town with few meetings, then its state), seconds of a
  // blank map. The home map warms this check while its drill zooms, so it is usually ready on arrival. Once the story is
  // showing, a new place keeps it on its last settled scope (label and data together) until the new level is known, so a
  // place change never blanks the page.
  const lastSettled = useRef<StoryScopeState | null>(null)
  if (asked.settled) lastSettled.current = asked
  const placeScope = asked.settled ? asked : lastSettled.current
  if (story && !placeScope) {
    const where = askedCity ?? (askedState ? (STATE_CODE_TO_NAME[askedState] ?? askedState) : 'the United States')
    return (
      <div className="folio stance-game stance-story" style={HOUSE_STYLE}>
        <PageSkeleton what={`the story for ${where}`} />
      </div>
    )
  }
  // #1708: the address already names a new place while the story still holds the last settled one. Until the new place is
  // known the Overview says it is loading it; it never shows the old place's headline, points or map under the new address.
  const placePending =
    !asked.settled && askedState
      ? { label: askedCity ? `${askedCity}, ${STATE_CODE_TO_NAME[askedState] ?? askedState}` : (STATE_CODE_TO_NAME[askedState] ?? askedState), stateCode: askedState }
      : null
  return <DataStoryForScope placeScope={placeScope ?? asked} placePending={placePending} site={site} />
}

/** The caption facts' reading counts for the points (#2077): the scope's own, and the national ones; null before the v4 reading. */
function readOf(f: TopicCaptionFacts | undefined, scoped: boolean): HeroRead | null {
  if (!f || f.reading !== 'v4') return null
  const counts = (x: { public_against_meetings?: number | null; public_for_meetings?: number | null; public_against_states?: number | null; disagreement_meetings?: number | null; disagreement_states?: number | null } | null | undefined) =>
    x ? { public_against_meetings: x.public_against_meetings, public_for_meetings: x.public_for_meetings, public_against_states: x.public_against_states, disagreement_meetings: x.disagreement_meetings, disagreement_states: x.disagreement_states } : null
  const nat = scoped ? f.wider?.find((w) => w.level === 'national') : f
  return { who: whoOf(f), national: counts(nat), place: scoped ? counts(f) : null }
}

/** The story itself, for a settled scope (#1564): every query below reads `placeScope.effective` once, at its level. */
function DataStoryForScope({ placeScope, placePending, site }: { placeScope: StoryScopeState; placePending: { label: string; stateCode: string } | null; site: ActiveSite | null }) {
  const { storyId = 'data-centers' } = useParams()
  const story = STORIES[storyId]
  const [sp, setSp] = useStorySearchParams()
  const reduced = usePrefersReducedMotion()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const playerId = useMemo(() => getStancePlayerId(), [])
  const savedPlace = useSavedLocation()

  // The scope lives in the URL: label, queries and charts all read it from here.
  // The URL keeps the place asked; the story speaks for the level with enough meetings (#1285, `useStoryScope`): a city
  // with fewer than 5 steps up to its state, a state with fewer to the country, and a note under the bar says why.
  const rawState = (sp.get('state') ?? '').trim().toUpperCase()
  const askedState = STATE_CODES.includes(rawState) ? rawState : undefined
  const askedCity = askedState ? (sp.get('city') ?? '').trim() || null : null
  const askedCounty = askedState ? (sp.get('county') ?? '').trim() || null : null
  const askedQuery = scopeQuery({ stateCode: askedState, city: askedCity, countyGeoid: askedCounty })
  const stateCode = placeScope.effective.stateCode
  const stateName = placeScope.effective.stateName
  const city = placeScope.effective.city
  const countyGeoid = placeScope.effective.countyGeoid
  const county = placeScope.effective.county
  // The label names the API's canonical city once the timeline answers (#2175); queries keep the city asked.
  const cityLabel = useScopeCityLabel(storyId, stateCode, city)
  const scope: StoryScope = useMemo(() => ({ stateCode, stateName, city, cityLabel, countyGeoid, county }), [stateCode, stateName, city, cityLabel, countyGeoid, county])
  const scopeKey = `${stateCode ?? ''}|${city ?? ''}|${countyGeoid ?? ''}`
  const screenParam = sp.get('screen') ?? ''

  const allScreens = useMemo(() => story?.screens ?? [], [story])
  const { data, status, refetch, retryFailed } = useStoryData(stateCode, city, undefined, countyGeoid)
  // #1694: two or more failed datasets get one notice at the top with one "Try again"; the screens' own buttons step back.
  const failedCharts = failedParts(status)
  const quietFailure = showFailureNotice(failedCharts)
  // The live stories (#1133), so the end of the story leads on to the next one, topic stories included.
  const { live: liveList } = useTopicStories()
  // What the maps compare (#2042): the same Compare menu, ?compare= / ?neutral= and v4 readings as the topic stories.
  const reading = useTopicReading({ topicId: story?.topicId ?? 0, sp, setSp, scope: { stateCode, city } })
  // #2080: the shown question's words, for every title and caption on the page.
  const chosenWords = useMemo(() => (reading.chosenQuestion ? questionPositions(topicPositions(storyId), reading.chosenQuestion) : null), [reading.chosenQuestion, storyId])
  // The caption's facts (#1125), keyed on the scope and the side the map reads, so the label and the numbers move together.
  const captionQ = useQuery({
    queryKey: ['caption-facts', storyId, stateCode ?? '', city ?? '', countyGeoid ?? '', ...(reading.side !== DEFAULT_SIDE || reading.propositionParam ? [reading.side, reading.propositionParam ?? ''] : [])],
    queryFn: () => fetchTopicCaptionFacts(storyId, stateCode, city, { side: reading.side, countyGeoid, ...(reading.propositionParam ? { proposition: reading.propositionParam } : {}) }),
    enabled: Boolean(story),
    staleTime: 5 * 60_000,
    retry: 1,
  })

  // What's coming up (#1302), for the Coming up screen's headline; the panel reads the same cache entry.
  const upcomingQ = useTopicUpcoming(storyId, stateCode, city)
  // Who's working on this (#1345): the same query (and cache entry) as the screen's panel.
  const nonprofitsQ = useTopicOrganizations(storyId, stateCode, city)
  // What happened next (#1314), for the chain screen's headline; the panel reads the same cache entry.
  const outcomesQ = useTopicOutcomes(storyId, stateCode, city)
  // #2644: the chain's Meetings figure is the caption facts' count (the map's), never the wider mention set
  // the outcomes response uses for data centers. While the facts load, the chain does not draw that figure.
  const chainMeetings: ChainMeetings | undefined = captionQ.isPending
    ? undefined
    : captionQ.isError
      ? { status: 'error' }
      : { status: 'ready', count: captionQ.data?.meetings ?? null }
  const chainHeadline = (topic: string, placeLabel: string) => {
    if (outcomesQ.isPending || captionQ.isPending) return 'Loading what happened next…'
    if (outcomesQ.isError) return 'What happened next could not be loaded right now.'
    return outcomesHeadline(outcomesQ.data, topic, placeLabel, chainMeetings)
  }
  // Data centers over time (#1348): sites narrow by state only, so a city's story reads its state (the label says so).
  const timelineQ = useQuery({
    queryKey: ['data-centers', 'sites-timeline', stateCode ?? ''],
    queryFn: () => fetchSitesTimeline(stateCode),
    enabled: storyId === 'data-centers',
    staleTime: 10 * 60_000,
    retry: 1,
  })

  // --- the question and the reader's two answers ------------------------------------------------------------------------
  const packId = story?.pack ?? ''
  // National AI-reading totals for the header's points (#1134).
  const nationalPositionsQ = useQuery({
    queryKey: ['story-national-positions', 'positions', 'national'],
    queryFn: () => fetchDataCenterPositions({}),
    enabled: Boolean(story?.speakerBasis),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const packQ = useQuery({ queryKey: ['stance', 'pack', packId], queryFn: () => fetchStancePack(packId), enabled: Boolean(story), retry: 1 })
  const question = packQ.data?.question ?? null
  // A screen with nothing on record for the place is left out of the story once its data has loaded (#1002): no step,
  // no pip, not reached by Next. Only chart screens drop (Overview and the question screens stay); a screen still
  // loading stays until known.
  // The Overview states the page's caption when it is a conclusion (#1134), the same one as the title and the home hero.
  const overviewCaption = useMemo(() => {
    const c = pickCaption(storyId, captionQ.data, scope, chosenWords)
    // #2077: the caption facts' meetings are the map's count; the Overview's headline and lead count read them, and wait for them.
    return {
      kind: c.kind,
      text: captionText(c, story?.topic ?? storyId),
      meetings: captionQ.data?.meetings ?? null,
      loading: captionQ.isPending,
    }
  }, [storyId, captionQ.data, captionQ.isPending, scope, story, chosenWords])
  const allTexts = useMemo(
    () =>
      allScreens.map((s) => {
        const t = s.kind === 'overview' && placePending ? placeLoadingText(placePending.label) : screenText(s, data, status, scope, question, overviewCaption)
        // #1330: where officials were for it and most public speakers against, the Who spoke up screen headlines it (the count is in its panel).
        if (s.id !== 'voices' || t.empty || t.failed) return t
        const dis = disagreementLine(recordedEvidence(captionQ.data), scope.stateName ? `In ${storyScopeLabel(scope)}` : 'Across America')
        return dis ? { ...t, headline: dis } : t
      }),
    [allScreens, data, status, scope, question, overviewCaption, captionQ.data, placePending],
  )
  // A screen with nothing on record, or all one clear outcome, drops out (#1002, #1509). Loading and failed
  // requests stay. The same decision is what the story quality report lists.
  const loadOf = (q: { isPending: boolean; isError: boolean }): LoadState => (q.isPending ? 'loading' : q.isError ? 'error' : 'ready')
  const gate = dataCenterStoryPlan({
    screens: allScreens,
    texts: allTexts,
    data,
    status,
    place: scope.stateName ? storyScopeLabel(scope) : null,
    upcoming: { load: loadOf(upcomingQ), data: upcomingQ.data },
    nonprofits: { load: loadOf(nonprofitsQ), data: nonprofitsQ.data },
    outcomes: { load: loadOf(outcomesQ), data: outcomesQ.data },
    timeline: { load: loadOf(timelineQ), data: timelineQ.data },
  })
  // On a wide screen the set is decided once (#1757): the full list is held until every request that decides it has
  // answered (or 2.5 s), then the empty ones drop in one step. A phone takes the live gate (nothing rebuilds there).
  const wideScreen = useMediaQuery('(min-width: 768px)')
  const settledIds = useSettledScreens({
    settle: wideScreen && !reduced,
    resetKey: `${storyId}|${scopeKey}`,
    holdIds: allScreens.map((s) => s.id),
    keptIds: allScreens.filter((_, i) => gate.keep[i]).map((s) => s.id),
    ready: gate.ready,
  })
  const keep = allScreens.map((s) => settledIds.includes(s.id))
  const keepKey = settledIds.join()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const storyScreens = useMemo(() => allScreens.filter((_, i) => keep[i]), [allScreens, keepKey])
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const storyTexts = useMemo(() => allTexts.filter((_, i) => keep[i]), [allTexts, keepKey])
  // A site page (#5254) shows its own few screens, an empty one included: it says so, where the story leaves it out.
  const siteIds = site ? (site.section?.screens ?? []) : null
  const siteAt = siteIds?.map((id) => allScreens.findIndex((s) => s.id === id)).filter((i) => i >= 0)
  const screens = siteAt ? siteAt.map((i) => allScreens[i]!) : storyScreens
  const texts = siteAt ? siteAt.map((i) => allTexts[i]!) : storyTexts
  const n = screens.length
  // The statements each contested screen asks (#981), and the reader's answers to them.
  const statements = useStoryStatements(packQ.data, playerId, stateCode, city)
  const choiceKey = useMemo(() => ['stance', 'choices', packId, stateCode ?? '', city ?? '', playerId], [packId, stateCode, city, playerId])
  const choiceQ = useQuery({
    queryKey: choiceKey,
    queryFn: () => fetchChoiceResults(packId, { stateCode, placeName: city ?? undefined, playerId }),
    enabled: Boolean(question),
    retry: 1,
    placeholderData: keepPreviousData,
  })
  // Answers the API has confirmed on this visit; they win over what was fetched before them.
  const [stored, setStored] = useState<Partial<Record<ChoiceMoment, string>>>({})
  const before = stored.before ?? choiceQ.data?.your.before ?? null
  const after = stored.after ?? choiceQ.data?.your.after ?? null
  const [pending, setPending] = useState<VoteState['pending']>(null)
  const [voteError, setVoteError] = useState<VoteState['error']>(null)
  const [fresh, setFresh] = useState(false)

  // One sound board, shared with the challenge's setting. Soft page-turn / idle cues while reading; lock when an answer lands (#966).
  const board = useMemo(() => createSoundBoard({ attach: false }), [])
  useEffect(() => {
    board.attach()
    return () => board.dispose()
  }, [board])
  // Sound is set in Settings or on the story bar (#1319, #5158); follow it live.
  useEffect(() => {
    const on = (e: Event) => {
      const next = Boolean((e as CustomEvent<boolean>).detail)
      if (next !== board.enabled) board.setEnabled(next)
    }
    window.addEventListener(SOUND_EVENT, on)
    return () => window.removeEventListener(SOUND_EVENT, on)
  }, [board])


  // Two places open the place dialog: the sentence in the top bar and the "Where?" screen.
  const [placeOpen, setPlaceOpen] = useState(false)
  const dialogOpen = placeOpen
  // The screen machine (#1224): landing, ?screen= sync, the cover, keys, swipe, re-aimed jumps (#1208) and focus, shared
  // with the topic stories.
  const { rootRef, wide, mode, active, activeRef, goTo } = useStoryScreens({
    // A site page scrolls like any page: it has no screens to land on, page through or write to the address.
    screens: site ? NO_SCREENS : screens,
    screenParam,
    setSp,
    scopeKey,
    resetKey: story,
    dialogOpen,
    reduced,
    plain: Boolean(site),
    // Soft page-turn when the reader advances (silent until Web Audio is unlocked by a click/key) (#966).
    onMove: () => board.play('open'),
  })
  useStoryEvents(site ? null : storyId, screens[active]?.id)
  const boxFlight = useBoxFlight()
  // The screen in view, read by each panel's frame without redrawing the story (#1411); set before paint so data-live is in step.
  const activeStore = useMemo(createActiveScreenStore, [])
  useLayoutEffect(() => activeStore.set(site ? ALL_SCREENS : (screens[active]?.id ?? null)), [activeStore, screens, active, site])
  useStoryBoxTransition(rootRef, active, reduced)
  // What Share sends and the tab says (#1938): the current screen's own heading and facts line, else the page's caption title
  // and basis (the Overview always speaks with the caption).
  const shareCopy = (() => {
    const topic = story?.topic ?? storyId
    if (placePending) return composeShareCopy({ topic, placeLabel: placePending.label })
    if (site?.section) return composeShareCopy({ screenHeading: `${site.section.title} · ${storyScopeLabel(scope)}`, topic, placeLabel: storyScopeLabel(scope) })
    const c = pickCaption(storyId, captionQ.data, scope, chosenWords)
    const cur = screens[active]
    const t = texts[active]
    let heading: string | undefined = t && !t.empty && !t.failed ? t.headline : undefined
    let context: string | undefined = t && !t.empty && !t.failed ? t.context : undefined
    // The three data screens write their own headline from their own request, as the screen draws it.
    if (cur?.kind === 'outcomes') [heading, context] = [outcomesQ.isPending || captionQ.isPending || outcomesQ.isError ? undefined : chainHeadline(topic, storyScopeLabel(scope)), undefined]
    if (cur?.kind === 'nonprofits') [heading, context] = [nonprofitsQ.data ? nonprofitsHeadline(nonprofitsQ.data, topic, storyScopeLabel(scope)) : undefined, undefined]
    if (cur?.kind === 'upcoming') [heading, context] = [upcomingQ.data ? upcomingHeadline(upcomingQ.data, topic, storyScopeLabel(scope)) : undefined, undefined]
    const own = cur && ['question', 'verdict'].includes(cur.kind) ? {} : screenShareParts({ overview: !cur || cur.kind === 'overview', heading, context })
    return composeShareCopy({ ...own, headline: captionText(c, topic), topic, placeLabel: sharePlaceLabel(scope.stateName, scope.cityLabel || scope.city), facts: [c.basis] })
  })()
  useExactDocumentTitle(shareCopy.title)
  // A reader who has stopped gets a calm cue on the screen's next step; first idle nudge plays a soft sound when sound is on (#966).
  useIdleNudge({
    rootRef,
    screen: `[data-panel="${active}"]`,
    resetKey: active,
    entranceMs: NUDGE_ENTRANCE_MS,
    onNudge: (first) => {
      if (first) board.play('open')
    },
  })

  // --- storing an answer -----------------------------------------------------------------------------------------------
  /** One POST. The answer carries the place given (the one in the URL unless the place has just been changed). */
  const store = useCallback(
    async (moment: ChoiceMoment, choice: string, code: string | undefined, community: string | null) => {
      if (!question) throw new Error('no question')
      const out = await postStanceChoice({
        player_id: playerId,
        pack_id: packId,
        question_id: question.question_id,
        moment,
        choice,
        state_code: code,
        place_name: code && community ? community : undefined,
      })
      setStored((s) => ({ ...s, [moment]: out.stance_choice_response.choice }))
      qc.setQueryData<ChoiceResults>(['stance', 'choices', packId, code ?? '', (code && community) || '', playerId], out.results)
      return out
    },
    [question, playerId, packId, qc],
  )
  const answer = useCallback(
    async (moment: ChoiceMoment, choice: string) => {
      if (!question || pending) return
      const first = (moment === 'before' ? before : after) == null
      board.play('lock')
      setPending({ moment, choice })
      setVoteError(null)
      try {
        await store(moment, choice, stateCode, city)
        if (moment === 'after') setFresh(true)
        // Legacy: a first "before" answer on an opening question screen carried the reader on. The story no longer opens on
        // that screen (#950); keep the advance only if the active panel is still a question kind.
        if (moment === 'before' && first) {
          const kind = screens[activeRef.current]?.kind
          if (kind === 'question') window.setTimeout(() => activeRef.current === 0 && goTo(1), reduced ? 0 : ANSWER_HOLD_MS)
        }
      } catch (err) {
        const message =
          errorStatus(err) === 429
            ? 'Too many answers just now. Wait a little, then try again. Your answer was not saved.'
            : 'Your answer could not be saved. Check your connection, then try again.'
        setVoteError({ moment, choice, message })
      } finally {
        setPending(null)
      }
    },
    [question, pending, before, after, board, store, stateCode, city, goTo, reduced, screens],
  )

  const answersRef = useRef({ before, after })
  answersRef.current = { before, after }
  const applyPlace = useCallback(
    (code: string | null, community: string | null) => {
      setSp(
        (prev) => {
          const next = new URLSearchParams(prev)
          if (code) next.set('state', code)
          else next.delete('state')
          if (code && community) next.set('city', community)
          else next.delete('city')
          // A place change always restarts on Overview (#1367); never keep the old place's ?screen=.
          if (site) next.delete('screen')
          else next.set('screen', 'overview')
          // #2332: a new story place resets the map's own drill, so the map follows the place chosen.
          next.delete(MAP_STATE_PARAM)
          next.delete(MAP_COUNTY_PARAM)
          return next
        },
        { replace: true },
      )
      // The question comes before the place, so an answer already given is stored again with the place the reader then names
      // (otherwise it could never count in that state's or community's split). Broadening to the country changes nothing stored.
      if (code && (code !== stateCode || (community ?? null) !== city)) {
        for (const moment of ['before', 'after'] as const) {
          const choice = answersRef.current[moment]
          if (choice) void store(moment, choice, code, community).catch(() => {})
        }
      }
    },
    [setSp, store, stateCode, city, site],
  )

  // Handlers the memoized panels call (#1411): the panel keeps the closure from the render that drew it, so what it calls must
  // always reach the latest one.
  const openOnSite = site
    ? (id: string) => {
        const to = sectionOfScreen(site.site, id)
        const at = { stateCode: askedState, city: askedCity }
        navigate(to ? siteHref(storyId, to.id, at) : `/stories/${encodeURIComponent(storyId)}${askedQuery}${askedQuery ? '&' : '?'}screen=${id}`)
      }
    : null
  const now = { goTo, applyPlace, answer, refetch, retryPack: () => void packQ.refetch(), screens, openOnSite }
  const latest = useRef(now)
  latest.current = now
  const goStable = useCallback((i: number) => latest.current.goTo(i), [])
  const applyPlaceStable = useCallback((code: string | null, community: string | null) => latest.current.applyPlace(code, community), [])
  const answerStable = useCallback((moment: ChoiceMoment, choice: string) => void latest.current.answer(moment, choice), [])
  const retryPackStable = useCallback(() => latest.current.retryPack(), [])
  const refetchStable = useCallback((chart: string) => latest.current.refetch(chart as never), [])
  const openScreenStable = useCallback((id: string) => {
    // On a site page, the page that shows the screen; the story has the ones no page shows (#5254).
    if (latest.current.openOnSite) return latest.current.openOnSite(id)
    const at = latest.current.screens.findIndex((x) => x.id === id)
    if (at >= 0) latest.current.goTo(at)
  }, [])

  if (!story) {
    return (
      <div className="folio stance-game stance-message" style={HOUSE_STYLE} role="alert">
        <h1>There is no such story.</h1>
        <p>
          <Link to={`/stories${scopeQuery(scope)}`}>See all data stories</Link>
        </p>
      </div>
    )
  }

  const label = storyScopeLabel(scope)
  // #993 / #1125: the title is the strongest statement the place's record supports (utils/storyCaption), from the caption
  // facts for exactly this scope; the home hero and the Overview state the same one. #1134: with its scoped subhead and
  // numbered points (the place's own figures where it has them, else national ones marked "Nationally:").
  const title = pickCaption(storyId, captionQ.data, scope, chosenWords)
  const subhead = captionSubhead(title, storyId, scope)
  // The title names another place (a broader scope's conclusion, or nationally the leading state): the scope's place control
  // goes in this line, on its name, else as a "Showing [place]" lead (#1234, as on the home card).
  const titleNamesScope = splitCaptionAtPlace(title, story.topic, scope) != null
  const subheadPlace = titleNamesScope
    ? null
    : (splitTextAtPlace(subhead, scopePlaceName(scope)) ?? { before: 'Showing ', place: scopePlaceName(scope), after: subhead ? `. ${subhead}` : '.' })
  const scopedPositions = data.positions as DataCenterPositionsResponse | null | undefined
  // #2077: the points' public-against and officials-against counts are the topic's readings (the map's meetings), not the older
  // data-center marts, once the caption facts are on the v4 reading. "Projects are being stopped" keeps its own set and says so.
  const heroRead = readOf(captionQ.data, Boolean(scope.stateName))
  // #1289: with too little on record to say which way the place leans, the editorial points ("Communities are saying no.")
  // would claim the lean the title just declined to; the basis states the facts instead.
  const points =
    title.kind === 'insufficient' || placePending || (scope.stateName && (status.positions ?? 'loading') === 'loading')
      ? []
      : storyHeroPoints(scope.stateName ? nationalPositionsQ.data : scopedPositions, scope.stateName ? scopedPositions : null, scope.stateName ? label : null, heroRead)
  const pointGroups = splitHeroPoints(points)
  const links = {
    dataCenters: `/data-centers${scopeQuery(scope)}`,
    decisions: `/browse-topics${scopeQuery(scope)}`,
  }
  // The progress segments' names (#1192): the screen's own word, "3 of 11: Sites", as the top bar shows it.
  const labels = screens.map((s) => s.eyebrow)
  // The end of the story leads on (#1102): the next live story, or every data story, keeping the place.
  const onward = nextStoryLink(storyId, scopeQuery(scope), liveList)
  const vote: VoteState = {
    question,
    loading: packQ.isLoading,
    failed: packQ.isError || (packQ.isSuccess && !question),
    onRetryLoad: retryPackStable,
    before,
    after,
    pending,
    error: voteError,
    onAnswer: answerStable,
  }
  // #2240: "America’s ▾ meetings …": a possessive after the place goes inside the place control, before its caret.
  const titleFolded = foldPlacePossessive(
    withTopicBlank(titleNamesScope ? title.template : title.template.map((p) => (typeof p !== 'string' && p.blank === 'place' ? title.place : p)), story.topic),
  )
  const titlePlace = placeWithPossessive(title.place, titleFolded.possessive)
  // A site page has one place control, under its heading (#5254).
  const placeBlank = (open: boolean, onOpenChange: (o: boolean) => void, display = storyPlaceDisplay(scope)) => site ? <>{display}</> : (
    <PlaceControl
      variant="blank"
      display={display}
      stateCode={stateCode}
      city={city}
      open={open}
      onOpenChange={onOpenChange}
      onApply={applyPlaceStable}
    />
  )
  // The opening's subhead, basis and points (#1282) sit in Overview's left column, under its headline: Overview is screen 1.
  const overviewLead = (
    <div className="stance-overview-lead">
      {(subhead || subheadPlace) && (
        // A div, not a p: the place control's dialog is a div.
        <div className="stance-title-subhead">
          {/* A broader scope's title (#1222): the place in scope is named, as the place control, in this line instead. */}
          {subheadPlace ? (
            <>
              {subheadPlace.before}
              {placeBlank(placeOpen, setPlaceOpen, subheadPlace.place)}
              {subheadPlace.after}
            </>
          ) : (
            subhead
          )}
        </div>
      )}
      {/* One sentence shows; the rest of the counts and the recordings line wait behind "How we counted". */}
      <BasisLine pending={captionQ.isPending} text={title.basis} className="stance-title-basis">
        <CoverageLine scope={scope} />
      </BasisLine>
      {/* #3578: follow the topic for alerts when it is on an agenda in a place the reader follows. */}
      <div className="mt-3">
        <FollowTargetButton targetType="topic" targetId={storyId} name={story.topic} showCount={false} compact />
      </div>
      {/* #1330: where officials were for it and most public speakers against, with a tap through to those meetings. */}
      {storyId === 'data-centers' && <PositionsSummary scope={scope} only="disagreement" />}
      {/* #1708: a state's list holds only the state's numbers; a point that fell back to the country is set apart. */}
      {pointGroups.own.length > 0 && (
        <ol className="stance-title-points" aria-label={scope.stateName ? `What the record shows for ${label}` : 'What the record shows, nationally'}>
          {pointGroups.own.map((pt) => (
            <li key={pt.icon}>
              <span className="stance-title-point-n">{pt.n}</span>
              <span>
                <strong>{pt.title}</strong> {pt.line}
              </span>
            </li>
          ))}
        </ol>
      )}
      {pointGroups.across.length > 0 && (
        <div className="stance-title-across" data-testid="points-across-us">
          <h3 className="stance-title-across-h">Across the U.S.</h3>
          <ol className="stance-title-points" aria-label="What the record shows across the U.S.">
            {pointGroups.across.map((pt) => (
              <li key={pt.icon}>
                <span className="stance-title-point-n">{pt.n}</span>
                <span>
                  <strong>{pt.title}</strong> {pt.line}
                </span>
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  )

  const panels = screens.map((s, i) => {
    const common = {
      screen: s,
      index: i,
      text: texts[i]!,
      scope,
      nextLabel: i < n - 1 ? screens[i + 1]!.eyebrow : null,
      onPrev: i > 0 ? () => goStable(i - 1) : undefined,
      onNext: () => goStable(i + 1),
    }
    // What every panel is drawn from besides the active screen (#1411): `active` is read by the frame from context, so
    // moving to the next screen redraws no panel; only a change in one of these does.
    const base = [s, i, common.text, scope, common.nextLabel, goStable] as const
    const voteDeps = [vote.question, vote.loading, vote.failed, vote.before, vote.after, vote.pending, vote.error] as const
    const panel = (deps: readonly unknown[], render: () => ReactNode) => <MemoPanel key={s.id} deps={[...base, ...deps]} render={render} />
    if (s.kind === 'question') return panel(voteDeps, () => <QuestionScreen {...common} vote={vote} />)
    if (s.kind === 'outcomes') {
      return panel([outcomesQ.isPending, outcomesQ.isError, outcomesQ.data, captionQ.isPending, captionQ.isError, captionQ.data?.meetings, story.topic, label, storyId, stateCode, city], () => (
        <StoryScreenFrame
          id={s.id}
          index={i}
          eyebrow={s.eyebrow}
          headline={chainHeadline(story.topic, label)}
          context="From the meetings where it came up to what the public said, what local bodies did, the state bills and what is next. Tap a step to see its records."
          nextLabel={common.nextLabel}
          onNext={common.onNext}
          onPrev={common.onPrev}
          right={
            <OutcomesChain
              topic={storyId}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={story.topic}
              actionWords={{ advanced: 'Approved', blocked: 'Denied' }}
              dataCenterStory
              onOpenScreen={openScreenStable}
              meetingsPending={captionQ.isPending}
              countedMeetings={chainMeetings}
            />
          }
        />
      ))
    }
    if (s.kind === 'timeline') {
      const sitesLabel = chartScopeLabel('sites', scope)
      return panel([timelineQ.isPending, timelineQ.isError, timelineQ.data, stateCode, reduced], () => (
        <StoryScreenFrame
          id={s.id}
          index={i}
          eyebrow={s.eyebrow}
          kicker={`${s.kicker ?? 'For context'} · source: ${contextSourceFor(s.id)}`}
          headline={
            timelineQ.isPending
              ? 'Loading data center sites over time…'
              : timelineQ.isError
                ? 'Data center sites over time could not be loaded right now.'
                : timelineHeadline(timelineQ.data, sitesLabel)
          }
          context={`Each site appears in the year of its start date; a site with no start date (a square) appears when a source first listed it, and may be older. Epoch AI sites move to operating as Epoch dates them; registry sites keep their status today.${scope.city && scope.stateName ? ` Sites are placed by state, so this shows ${scope.stateName}.` : ''}`}
          nextLabel={common.nextLabel}
          onNext={common.onNext}
          onPrev={common.onPrev}
          figureFirst
          boxes={<ScreenBoxes spec={sitesTimelineBoxes(timelineQ.data?.years, sitesLabel, restingCounts(timelineQ.data))} />}
          right={<SitesTimelinePanel res={timelineQ.data} scopeLabel={sitesLabel} stateCode={stateCode} screenId={s.id} reduced={reduced} />}
        />
      ))
    }
    if (s.kind === 'nonprofits') {
      return panel([nonprofitsQ.isPending, nonprofitsQ.isError, nonprofitsQ.data, story.topic, label, storyId, stateCode, city], () => (
        <StoryScreenFrame
          id={s.id}
          index={i}
          eyebrow={s.eyebrow}
          headline={
            nonprofitsQ.isPending
              ? 'Loading nonprofits…'
              : nonprofitsQ.isError
                ? 'The nonprofits could not be loaded right now.'
                : nonprofitsHeadline(nonprofitsQ.data, story.topic, label)
          }
          context="Nonprofits tied to data centers by the record: named in a meeting on them, a 990 mission or name that names them, or an IRS category in the field. Strongest evidence first, from IRS and Form 990 filings."
          nextLabel={common.nextLabel}
          onNext={common.onNext}
          onPrev={common.onPrev}
          boxes={<ScreenBoxes spec={nonprofitsBoxes(nonprofitsQ.data, label)} />}
          right={
            <NonprofitsPanel
              topic={storyId}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={story.topic}
              basePath={`/stories/${storyId}`}
            />
          }
        />
      ))
    }
    if (s.kind === 'upcoming') {
      return panel([upcomingQ.isPending, upcomingQ.isError, upcomingQ.data, story.topic, label, storyId, stateCode, city], () => (
        <StoryScreenFrame
          id={s.id}
          index={i}
          eyebrow={s.eyebrow}
          record={recordFor(s.id, scope)}
          headline={
            upcomingQ.isPending
              ? "Loading what's coming up…"
              : upcomingQ.isError
                ? "What's coming up could not be loaded right now."
                : upcomingHeadline(upcomingQ.data, story.topic, label)
          }
          context="Scheduled meetings and public hearings from today on, with the agenda, livestream or notice to take part, and the state bills still open. Nothing here is estimated."
          nextLabel={common.nextLabel}
          onNext={common.onNext}
          onPrev={common.onPrev}
          boxes={upcomingQ.data ? <UpcomingBoxes data={upcomingQ.data} scopeLabel={label} /> : null}
          right={
            <UpcomingPanel
              topic={storyId}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={story.topic}
              basePath={`/stories/${storyId}`}
              widerQuery={site ? 'section=calendar' : undefined}
            />
          }
        />
      ))
    }
    if (s.kind === 'next-steps') {
      return panel([story.topic, label, storyId, stateCode, city], () => (
        <StoryScreenFrame
          id={s.id}
          index={i}
          eyebrow={s.eyebrow}
          headline="What you can do next"
          context="Meetings you can attend, the nonprofits on record, and a way to find your own town. Every line is from a real record; where we have none, it says so."
          nextLabel={common.nextLabel}
          onNext={common.onNext}
          onPrev={common.onPrev}
          right={
            <NextStepsPanel
              topic={storyId}
              stateCode={stateCode}
              city={city}
              scopeLabel={label}
              subject={story.topic}
              basePath={`/stories/${storyId}`}
            />
          }
        />
      ))
    }
    if (s.kind === 'verdict') {
      return panel([...voteDeps, choiceQ.data, choiceQ.isError, fresh, links.dataCenters, links.decisions], () => (
        <VerdictScreen {...common} vote={vote} results={choiceQ.data} resultsFailed={choiceQ.isError} fresh={fresh} links={links} />
      ))
    }
    const overview = s.kind === 'overview'
    const saidLine = overview ? optionLabel(question, before) : null
    // The overview's lead is built each render; it is drawn again only when what it says changes.
    const leadKey = overview ? JSON.stringify([title, subhead, subheadPlace, points, label, storyId, placeOpen, stateCode, city, placePending]) : ''
    const readingKey = overview ? sp.toString() : ''
    // Only the Overview draws the pending place, so only its panel is keyed on it: the other screens keep their
    // memo and are not drawn again when the address changes.
    const pendingHere = overview ? placePending : null
    return panel([data, status, statements.get(s.id), saidLine, leadKey, captionQ.data?.meetings, captionQ.data?.meetings_listed, pendingHere?.label, readingKey, reading.stance, reading.stanceQ.data, reading.divergence, reading.loading, reading.stanceQ.isError], () => (
      <StoryScreenView
        {...common}
        data={data}
        status={status}
        onBroaden={applyPlaceStable}
        onRetry={() => s.chart && refetchStable(s.chart)}
        quietFailure={quietFailure}
        // #1708: while a new place is pending, nothing worded for the last place stands on the Overview: not
        // what was said there, not its statement. The question is not asked here (#1709): its answer buttons live
        // on the vote screen, so the Overview does not show a question it cannot answer.
        stance={pendingHere || site ? undefined : statements.get(s.id)}
          stateQuery={site ? 'section=map' : undefined}
        said={pendingHere ? null : saidLine}
        lead={overview && !placePending && !site ? overviewLead : null}
        // #1834: local-government news for this story's topic and place, after the figure.
        after={overview && !placePending && !site ? <NewsBlock topic={storyId} stateCode={stateCode} city={city} scopeLabel={label} /> : null}
        pending={pendingHere}
        reading={overview ? reading : undefined}
        topicId={story.topicId}
        topicSlug={storyId}
        carryReading={reading.carryReading}
        readMeetings={overview ? (captionQ.data?.meetings ?? null) : undefined}
        meetingsTopic={overview ? meetingsDrillTopic(storyId, captionQ.data, city) : null}
      />
    ))
  })

  if (site) {
    const { section } = site
    const asked = { stateCode: askedState, city: askedCity }
    const saved = placeToScope(savedPlace)
    const town = askedState && askedCity ? { stateCode: askedState, city: askedCity } : saved?.city ? { stateCode: saved.stateCode, city: saved.city } : null
    // The town and Who decides pages speak for the town asked, even where the topic's own counts step up to its state.
    const ownPlace = section?.extra === 'town' || section?.extra === 'who-decides'
    const askedLabel = askedState ? (askedCity ? `${askedCity}, ${STATE_CODE_TO_NAME[askedState]}` : STATE_CODE_TO_NAME[askedState]!) : 'National'
    const lineOf = (id: string): string | null => {
      if (id === 'upcoming') return upcomingQ.data ? upcomingHeadline(upcomingQ.data, story.topic, label) : null
      if (id === 'outcomes') return outcomesQ.data && !captionQ.isPending ? chainHeadline(story.topic, label) : null
      const t = allTexts[allScreens.findIndex((s) => s.id === id)]
      return t && !t.loading && !t.failed ? t.headline : null
    }
    const tileLine = (s: (typeof site.site.sections)[number]) =>
      s.extra === 'town'
        ? town
          ? `What ${town.city}’s own meetings said, and what is coming up there.`
          : 'See what your own town’s meetings said.'
        : s.extra === 'news'
          ? 'News stories and the newest meetings where it came up.'
          : s.extra === 'who-decides'
            ? 'The council and boards in your town, and who sits on them.'
            : s.id === 'map'
              ? 'See it on the map, by state and county.'
              : lineOf(s.screens[0]!)
    return (
      <TopicSiteFrame
        active={site}
        place={asked}
        town={town}
        scopeLabel={ownPlace ? askedLabel : (placePending?.label ?? label)}
        note={
          !ownPlace && placeScope.resolved.reason && !placePending ? (
            <ScopeNote short={placeScope.resolved.short ?? placeScope.resolved.reason} full={placeScope.resolved.reason} level={placeScope.resolved.level} />
          ) : undefined
        }
        headline={
          captionQ.isPending || placePending ? (
            <><span className="sr-only">Loading {story.topic}</span><InlineSkeleton width="18rem" /></>
          ) : (
            <>
              {captionText(title, story.topic)} <HowCalculated caption={title} />
            </>
          )
        }
        share={shareCopy}
        placeOpen={placeOpen}
        onPlaceOpenChange={setPlaceOpen}
        onApply={applyPlace}
      >
        {!section && (
          <>
            {!placePending && <div className="folio stance-game stance-story topic-site-panels" data-mode="stacked" style={HOUSE_STYLE}>{overviewLead}</div>}
            <TopicSiteTiles
              tiles={site.site.sections.map((s) => ({
                id: s.id,
                label: s.id === 'town' && town ? town.city : s.label,
                line: placePending ? null : tileLine(s),
                href: siteHref(storyId, s.id, s.id === 'town' && town ? town : asked),
              }))}
            />
          </>
        )}
        {section?.extra === 'town' && <TopicSiteTown site={site.site} stateCode={askedState} city={askedCity} onAskPlace={() => setPlaceOpen(true)} />}
        {section?.extra === 'who-decides' && <TopicSiteWhoDecides site={site.site} stateCode={askedState} city={askedCity} onAskPlace={() => setPlaceOpen(true)} />}
        {(screens.length > 0 || section?.extra === 'news' || !section) && (
          <div className="folio topic-site-after stance-game stance-story topic-site-panels" data-mode="stacked" style={HOUSE_STYLE}>
            {/* News first, on the front page and on Latest. */}
            {(!section || section.extra === 'news') && <NewsBlock topic={storyId} stateCode={stateCode} city={city} scopeLabel={label} />}
            <ActiveScreenContext.Provider value={activeStore}>{panels}</ActiveScreenContext.Provider>
          </div>
        )}
      </TopicSiteFrame>
    )
  }

  return (
    <div
      className="folio stance-game stance-story"
      style={HOUSE_STYLE}
      ref={rootRef}
      data-mode={mode}
      data-fade={reduced ? '' : undefined}
      data-sbar={wide ? undefined : ''}
    >
      <ScopeBar
        backTo={`/stories${scopeQuery(scope)}`}
        backLabel="← Data stories"
        // The one exit (#1234, owner 2026-11-27): Close (×) top right, back to the home page with the place kept. The bar
        // drops "← Data stories" and the "Showing:" row; the title's place control is the place switcher.
        note={
          // #1708: the note explains the last settled place; it is left out while a new place is pending.
          placeScope.resolved.reason && !placePending ? (
            // Why the story shows a wider place than the one asked (#1285); the URL keeps the reader's choice.
            <ScopeNote short={placeScope.resolved.short ?? placeScope.resolved.reason} full={placeScope.resolved.reason} level={placeScope.resolved.level} />
          ) : undefined
        }
        extra={<StorySoundToggle />}
        close={<StoryClose to={storyCloseHref(storyId, askedQuery)} escape={!dialogOpen} />}
        title={story.title}
        shareTitle={shareCopy.title}
        shareText={shareCopy.text}
        label={label}
        heading={
          <>
          <SentenceHeading
            // A place blank that isn't the scope (nationally, the leading state) is plain text, not the place control (#1234).
            // #1708: while a new place is pending the title says so, with the place control still in it so the reader can
            // change place or back out. The last place's verdict ("America hates …") must not stand over a screen that
            // reads "Loading Texas…".
            template={
              placePending
                ? ['Loading ', { blank: 'place' }, '…']
                : titleFolded.template
            }
            blanks={[
              {
                id: 'place',
                label: 'Place',
                value: stateCode ?? '',
                display: placePending ? placePending.label : titlePlace,
                options: [],
                onChange: () => {},
                control: placeBlank(placeOpen, setPlaceOpen, placePending ? placePending.label : titlePlace),
              },
              {
                id: 'topic',
                label: 'Topic',
                value: storyId,
                display: story.topic,
                // Every live story (#1224); choosing one opens it on its Overview, keeping the place.
                options: storyTopicOptions(liveList, storyId, story.topic),
                onChange: (v) => {
                  if (rootRef.current) {
                    boxFlight.launch({ source: rootRef.current, targetSelector: '.stance-story [data-live], .stance-story [data-panel="0"]' })
                  }
                  navigate(storyStartHref(v, scopeQuery(scope)))
                },
              },
            ]}
            after={placePending ? undefined : <HowCalculated caption={title} />}
          />
          </>
        }
        stateCode={stateCode}
        stateName={stateName}
        city={city}
        current={screens[active]?.eyebrow ?? ''}
        // #5146: keep only the clean primary tab bar (`shortcuts`); remove the redundant 16-step second row.
        shortcuts={<StoryShortcuts screens={screens} active={active} onJump={goTo} stateCode={stateCode} city={city} onApply={applyPlace} onAskPlace={() => setPlaceOpen(true)} />}
        placeOpen={placeOpen}
        onPlaceOpenChange={setPlaceOpen}
        onApply={applyPlace}
      />
      <StoryFailureNotice failed={failedCharts} onRetry={retryFailed} />
      <p className="folio-sr-only" aria-live="polite">
        {screens[active] ? `${screens[active]!.eyebrow}. ${texts[active]!.headline}` : ''}
      </p>
      <div className="stance-body">
        {/* Wide screens: keyed by which screens are in the story. When empty screens drop out (#1002) the list is rebuilt
            whole, because the pinned layout has moved the old screens into its own wrappers and React can't remove them
            one by one. A phone's layout moves nothing, so there the list is kept and a screen that drops out is simply
            removed (#1731): the screens that stay, and their charts, are built once. */}
        <div className="stance-acts" key={actsKey(mode, keepKey)}>
          <ActiveScreenContext.Provider value={activeStore}>
          {panels}
          </ActiveScreenContext.Provider>
        </div>
        {/* After the last screen, outside the screens ([data-panel]) the scroller counts: the way on to the next story. */}
        {/* The story ends on its last screen (#1234): at most a small plain-text link on to another story, never a button.
            The home page is where readers pick the next story. */}
        {onward.next && (
          <p className="story-another">
            <Link to={onward.href}>Another story: {onward.next.title}</Link>
          </p>
        )}
      </div>
      {/* The one way forward (#1234, owner 2026-11-27): a green Next fixed at the bottom right on every screen, desktop and
          phone. Cover: starts the story; a screen: the next screen; the last screen: the next story, keeping the place. */}
      {active < n - 1 ? (
        <StoryNextButton label="Next" ariaLabel={`Next: ${screens[active + 1]?.eyebrow ?? ''}`.replace(/: $/, '')} onClick={() => goTo(Math.min(activeRef.current + 1, n - 1))} />
      ) : (
        <StoryNextButton
          label="Done"
          ariaLabel="Done: close the story"
          href={storyCloseHref(storyId, scopeQuery(scope))}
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
          nextLabel={active < n - 1 ? (screens[active + 1]?.eyebrow ?? null) : null}
          onNext={() => goTo(Math.min(activeRef.current + 1, n - 1))}
          withNext={false}
          prevLabel={active > 0 ? (screens[active - 1]?.eyebrow ?? null) : null}
          onPrev={() => goTo(Math.max(activeRef.current - 1, 0))}
          storyHref={onward.href}
          storyLabel={onward.label}
          storyIsNext={onward.next != null}
        />
      )}
      <p className="stance-keys">Keys: PageDown, Space or ↓ next · PageUp, Shift+Space or ↑ back · Home and End jump to the ends</p>
    </div>
  )
}
