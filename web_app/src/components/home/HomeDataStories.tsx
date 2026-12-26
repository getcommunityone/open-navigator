import HomeStoryCardBody from './HomeStoryCardBody'
import { useEffect, useMemo, useRef, useState } from 'react'
import BasisLine from '../stance/BasisLine'
import Bar from '../loading/Bar'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import '../loading/loading.css'
import { splitBasis } from '../../utils/basisLead'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { fetchDataCenterMeetingMentions, fetchDataCenterPositions } from '../../api/dataCenters'
import { STORIES, scopeQuery, storyScopeLabel } from '../../utils/dataStory'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { fetchTopicCaptionFacts, fetchTopicStates } from '../../api/topics'
import { useQuestionReads } from '../../hooks/useQuestionReads'
import { withoutJevReadings } from './questionReads'
import { DEFAULT_SIDE } from './readingKey'
import { CAPTION_COPY, captionSubhead, heroCaption, heroTitleStyle, pickCaption, storyStartLabel, withoutHeadlineCount } from '../../utils/storyCaption'
import '../../styles/story-actions.css'
import { askedStory as askedStoryOf, homeDataCenterQueriesActive, withStory } from '../../utils/homeTopic'
import { storyTopicOptions } from '../../utils/storyNav'
import HomeTopicStoryCard, { HomeStoryDrill, HomeStoryKpiSlot } from './HomeTopicStoryCard'
import HomeCandidateTopicCard from './HomeCandidateTopicCard'
import { useHotTopics } from '../../hooks/useHotTopics'
import { allTopicPills, menuTopicPills, ROW_LIMIT, parsePillSort, sortHotPills, type HotPill } from '../../utils/hotTopics'
import { prefetchHeroTopic } from '../../utils/heroPrefetch'
import HomeStoryTitle, { HomeStorySubhead } from './HomeStoryTitle'
import StepUpScopeLine from './StepUpScopeLine'
import { useTopicStories } from '../../hooks/useTopicStories'
import { prefetchStoryScope, useStoryScope } from '../../hooks/useStoryScope'
import { stateMapTopologyQuery, type StateQuote } from './StoryStatesMap'
import HomeStoryMap from './HomeStoryMap'
import { HeroMapHostProvider, HeroMapSlot, useHeroMap } from './heroMapHost'
import { buildTopicMapProps } from './topicMapProps'
import { HomeKpiRows } from './HomeOutcomesScroller'
import { useInsightYears } from '../chart/useInsightYears'
import { useInsightHeatConcern } from '../chart/useInsightHeatConcern'
import MapDrillBar from '../stance/MapDrillBar'
import { useMapDrill } from '../../hooks/useMapDrill'
import HomeOutcomesScroller from './HomeOutcomesScroller'
import { HOME_CARD_PHONE_QUERY } from './HomeStoryCardBody'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { useLoadTimeout } from '../../hooks/useLoadTimeout'
import { storyStartHref } from '../../utils/storyNav'
import { scopedMeetingHref } from '../stance/quoteCardUtils'
import { topicPositions } from '../../utils/topicPositions'
import CoverageLine from '../stance/CoverageLine'
import { track } from '../../lib/analytics'
import HomeNonprofitGrants from './HomeNonprofitGrants'
import HomeWorkforceFunders from './HomeWorkforceFunders'
import HomeBusinessPrograms from './HomeBusinessPrograms'
import { storyHref } from '../../utils/storyPath'


interface Props {
  /** The home page's place, so the Start button and the topic links carry it (CLAUDE.md, scope label rule). */
  stateCode?: string
  city?: string | null
  /**
   * A place picked in the title's place control (#1206): a state (and city), or null/null for the United States. The home
   * page applies it the way the header's place control does, so every label and the data move together.
   */
  onPlaceApply?: (stateCode: string | null, city: string | null) => void
}

const STORY = STORIES['data-centers']!
const RESOLVING_HEADLINE_CLASS = 'font-display home-story-headline'
/** A state's map passages, in order (speakers' own words first, then the API's map-quote meetings, #1230), at most this many. */
const QUOTES_PER_STATE = 12

/** #2712 (owner): the phone's context sentence carries the national meeting count ("At 2,493 local meetings across the
 *  country, …"). Only the sentence that opens "At local meetings" takes it; with no real count it is unchanged. */
export function withMeetingCount(sentence: string | null, count: number): string | null {
  if (!sentence || count <= 0 || !sentence.startsWith('At local meetings')) return sentence
  return `At ${count.toLocaleString('en-US')} local meetings${sentence.slice('At local meetings'.length)}`
}

function pushQuote(out: Map<string, StateQuote[]>, code: string, q: StateQuote) {
  const list = out.get(code)
  if (!list) out.set(code, [q])
  else if (list.length < QUOTES_PER_STATE) list.push(q)
}

/**
 * Home `#data-stories`, the top of the home page (#975, #985, #989, #995):
 * - the story's title from the caption picker (#1125), the same one the story header and Overview use, for the page's
 *   scope, with its scoped subhead (#1134), basis line, Start and Next story (the numbered points were removed at the
 *   owner's request, #1182: they took too much of the first screen);
 * - a US map of small boxes in each state's shape (#1087), split by the real counts of speakers for, against, asking a
 *   question or taking no side where any are on record, each state linking to its story, and a card quoting one of the
 *   state's real passages, verbatim, with where and when it was said;
 * - the headline topic picker switches the story the card shows.
 */

/** #2916: a topic name inside a sentence, lower case except brand names ("Flock and license plate readers" keeps Flock). */
const PROPER_WORDS = new Set(['Flock'])
export function subjectWords(name: string): string {
  return name
    .split(' ')
    .map((w) => (PROPER_WORDS.has(w) ? w : w.toLowerCase()))
    .join(' ')
}

export default function HomeDataStories(props: Props) {
  return (
    <HeroMapHostProvider>
      <HomeDataStoriesInner {...props} />
    </HeroMapHostProvider>
  )
}

function HomeDataStoriesInner({ stateCode, city = null, onPlaceApply }: Props) {
  const stateName = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null
  // The place asked (the URL keeps it) and the place the story speaks for (#1285): a city with fewer than 5 meetings steps
  // up to its state, a state with fewer to the country, and the subtitle says why. Title, counts, quotes and map follow it.
  const asked = { stateCode, stateName, city: stateCode ? city : null }
  const q = scopeQuery(asked)
  const topicId = STORY.topicId
  const [sp, setSp] = useSearchParams()
  // #2421 / #3479: while another topic's card is shown, data-centers caption, map, quotes, timeline and question reads
  // wait — only the shown topic's card fetches. #3077: the map reads checked Claude meeting reads, never Jev's (#3044).
  const askedStoryParam = askedStoryOf(sp)
  const dcActive = homeDataCenterQueriesActive(askedStoryParam)
  const placeScope = useStoryScope('data-centers', CAPTION_COPY['data-centers']!.topic, stateCode, asked.city, dcActive)
  const scope = { ...placeScope.effective, stateCode: placeScope.effective.stateCode }
  const label = storyScopeLabel(scope)
  // The title (#1125): the caption picker over the caption facts for the scope used, shared with the story header.
  const dcFacts = useQuery({
    queryKey: ['caption-facts', 'data-centers', scope.stateCode ?? '', scope.city ?? ''],
    queryFn: () => fetchTopicCaptionFacts('data-centers', scope.stateCode, scope.city, { side: DEFAULT_SIDE }),
    // #3077: no Jev reading reaches the caption (#3044); it says what our own records show.
    select: withoutJevReadings,
    enabled: dcActive,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // Disabled queries stay pending with no data; only the data-centers card reads this flag (#3479).
  const pending = dcActive && dcFacts.isPending
  const dcCaption = pickCaption('data-centers', dcFacts.data, scope)
  // #2626: on a wide screen the map title says the shown state's count ("89 meetings where data centers came up · Alabama"), so
  // the hero line that says it again ("Alabama had 89 meetings on data centers.") is dropped there. A phone keeps it: its map
  // title is for screen readers only (#2518).
  const phone = useMediaQuery(HOME_CARD_PHONE_QUERY)
  const heroLine = phone ? placeScope.resolved.heroLine : null
  const titleSaysCount = !phone && placeScope.resolved.heroLine != null
  // #2740: a plain-volume headline gives the count ("Alabama talked about data centers in 89 meetings."). On a wide screen the
  // KPI strip above the map says it, so the headline drops it; on a phone the headline keeps it and the line under Start
  // ("Alabama had 89 meetings on data centers.") is not said again.
  const phoneHeadlineSaysCount = phone && dcCaption.kind === 'volume' && placeScope.resolved.heroLine != null
  const dcCaptionShown = phone ? dcCaption : withoutHeadlineCount(dcCaption)
  const dcSubhead0 = titleSaysCount || phoneHeadlineSaysCount ? null : (heroLine ?? placeScope.resolved.reason) ?? captionSubhead(dcCaption, 'data-centers', scope)
  const dcTopic = CAPTION_COPY['data-centers']!.topic
  // #2493: when the paragraph already gives the shown scope's meeting count ("so this shows Alabama (89 meetings)"), the grey line is not said again.
  const subheadSaysCount = (sub: string | null, basis: string | null): boolean => {
    const counts = splitBasis(basis).lead.match(/\d[\d,]*(?= meetings?)/g)
    return Boolean(sub && counts && counts.length > 0 && counts.every((n) => sub.includes(`${n} meeting`)))
  }
  const dcHero = heroCaption(pending, dcCaptionShown, scope)
  // Which story the card shows (#1025): Data centers by default; Browse topics switches it, carried as ?story= so a
  // refresh, a deep link or Back keeps it (CLAUDE.md, scope via the URL).
  // How the topic pills are ordered (#1498): URL so refresh / deep-link keep the user's sort.
  const pillSort = parsePillSort(sp.get('pillSort'))
  // The map's hover card goes in the text column, under Start (#1277), never over the map.
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const [kpiSlot, setKpiSlot] = useState<HTMLDivElement | null>(null)
  // Any live topic story can be shown (#1133); a rising or heated topic with no story gets the meeting view (#1416);
  // an unknown ?topic= shows data centers.
  const topicStories = useTopicStories()
  const hot = useHotTopics(topicStories.live, stateCode, asked.city)
  const askedStory = askedStoryOf(sp)
  const topicDef = askedStory ? topicStories.stories[askedStory] : undefined
  const candidate = !topicDef && askedStory && askedStory !== 'data-centers' ? hot.yoy?.topics.find((t) => t.slug === askedStory) : undefined
  // A deep-linked topic we cannot place yet: hold the hero (no data-centers flash) until the catalog and yoy have answered.
  const resolving = Boolean(askedStory && askedStory !== 'data-centers' && !topicDef && !candidate && (topicStories.pending || hot.pending))
  const resolveTimeout = useLoadTimeout(resolving)
  const resolvingTitle = askedStory ? askedStory.replace(/[-_]+/g, ' ').replace(/\b[a-z]/g, (c) => c.toUpperCase()) : 'Data stories'
  const story = topicDef || candidate ? askedStory : 'data-centers'
  // The row: the hot pills (sorted per ?pillSort=), plus the shown topic when it is not among them (a deep link).
  const pills = useMemo<HotPill[]>(() => {
    const base =
      !candidate || hot.pills.some((p) => p.id === story)
        ? hot.pills
        : [
            {
              id: candidate.slug,
              title: candidate.name,
              topicId: candidate.topic_id,
              live: false,
              rise: null,
              heat: null,
              heatRated: 0,
              score: 0,
              meetings: candidate.meetings_b,
            } satisfies HotPill,
            ...hot.pills,
          ]
    return sortHotPills(base, pillSort)
  }, [hot.pills, candidate, story, pillSort])
  // The headline's topic menu lists the header chip bar's topics in its order (#1709): national, stories only.
  const nationalHot = useHotTopics(topicStories.live, null, null)
  const menuPills = useMemo(
    () => menuTopicPills(allTopicPills(topicStories.live, nationalHot.yoy), 'data-centers', story),
    [topicStories.live, nationalHot.yoy, story],
  )
  const scopeLevel = scope.city ? 'city' : scope.stateCode ? 'state' : 'national'
  const [pendingId, setPendingId] = useState<string | null>(null)
  const switchSeq = useRef(0)
  const qc = useQueryClient()
  useEffect(() => {
    if (stateCode) void qc.prefetchQuery(stateMapTopologyQuery)
  }, [qc, stateCode])
  const hasStory = (id: string) => id === 'data-centers' || Boolean(topicStories.stories[id])
  const prefetch = (id: string) => {
    const m = pills.find((x) => x.id === id)
    if (!m) return Promise.resolve()
    return prefetchHeroTopic(qc, { id, topicId: m.topicId ?? topicStories.stories[id]?.topicId ?? null, story: hasStory(id) }, stateCode, asked.city)
  }
  // ?topic= (the legacy ?story= still reads) keeps the place and replaces history, so Back leaves the page (#1350).
  // The switch (#1416): the new topic's data is prefetched first (up to 1.5 s), then the card swaps. A newer pick supersedes
  // an older one. No particle flight (#1550): the card's own short fade carries the change.
  const selectStory = (next: string) => {
    if (next === story && !pendingId) return
    const mine = ++switchSeq.current
    setPendingId(next)
    const wait = Promise.race([prefetch(next), new Promise((r) => window.setTimeout(r, 1500))])
    void wait.then(() => {
      if (mine !== switchSeq.current) return
      setSp((prev) => withStory(prev, next), { replace: true, preventScrollReset: true })
      setPendingId(null)
    })
  }
  // A place change zooms the hero map like the Data Explorer (#1550): national -> state grows the state out of its place
  // on the national map, state -> national shrinks it back, state -> state crossfades.
  const placeSeq = useRef(0)
  const applyPlace = onPlaceApply
    ? (code: string | null, c: string | null) => {
        const mine = ++placeSeq.current
        if (!code) {
          onPlaceApply(null, null)
          return
        }
        const m = pills.find((x) => x.id === story)
        const warm = prefetchHeroTopic(qc, { id: story, topicId: m?.topicId ?? topicStories.stories[story]?.topicId ?? null, story: hasStory(story) }, code, c)
        void Promise.race([warm, new Promise((r) => window.setTimeout(r, 1200))]).then(() => {
          if (mine === placeSeq.current) onPlaceApply(code, c)
        })
      }
    : undefined
  // The topic word in the headline opens the scoped topic picker.
  const topicWord = topicDef ? (CAPTION_COPY[story]?.topic ?? subjectWords(topicDef.subject)) : candidate ? candidate.name : dcTopic
  const topicControl = { value: story, options: storyTopicOptions(menuPills, story, topicWord, ROW_LIMIT), onPick: selectStory }
  // National: every state's own count, and each state's passages to quote (#1230): real public meetings only, meetings
  // where the public mostly opposed first, then newest first (the API's map-quote pick).
  // #3408: these per-state quotes feed only the national map's hover cards (a drilled map quotes its counties, #2606), so a
  // drilled state does not download them; they load when the reader goes back to the country.
  const mapDrill = useMapDrill()
  const mapState = mapDrill.state ?? scope.stateCode
  const national = useQuery({
    queryKey: ['home', 'story-map', 'meeting-mentions', 'quotes-per-state', 3],
    queryFn: () => fetchDataCenterMeetingMentions({ quotesPerState: 3 }),
    enabled: dcActive && !mapState,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // Speakers' own words with their recorded side, preferred over a meeting passage where a state has them.
  const speakers = useQuery({
    // Up to 3 quotes per state and side, named speakers ("Rob D.") first, so most states' cards can say who spoke.
    queryKey: ['home', 'story-map', 'positions', 'per-state', 3],
    queryFn: () => fetchDataCenterPositions({ limit: 10, perState: 3 }),
    enabled: dcActive && !mapState,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // The map's meetings and colours are the topic's v4 readings (#2077), the same as the story's Overview map (#2042): one set of
  // meetings, the public's position by default, "Exclude neutral" ticked. The speakers above only supply each state's quotes.
  const topicStates = useQuery({
    // #3408: the map reads only each state's counts here (`states`), never `newest`, so it asks for no passages: the
    // same entry the hero prefetch warms, and a much smaller payload than the 3-per-state read.
    queryKey: ['topic-story', topicId, 'states', 0],
    queryFn: () => fetchTopicStates(topicId, { quotes_per_state: 0 }),
    enabled: dcActive,
    staleTime: 5 * 60_000,
    retry: 1,
  })
  // #2712 (owner): on a phone the national map has no count title; the count leads the context sentence instead.
  const nationalCount = phone && !scope.stateCode ? (topicStates.data?.states ?? []).reduce((a, s) => a + Math.max(0, s.meetings), 0) : 0
  const dcSubhead = withMeetingCount(dcSubhead0, nationalCount)
  const positions = topicPositions('data-centers')
  const quotes = useMemo(() => {
    const out = new Map<string, StateQuote[]>()
    const sides = speakers.data?.quotes
    for (const side of ['against', 'for', 'question'] as const) {
      for (const sq of sides?.[side] ?? []) {
        if (!sq.state_code || !sq.quote) continue
        pushQuote(out, sq.state_code, {
          place: [sq.jurisdiction_name, sq.state_code].filter(Boolean).join(', '),
          side,
          speakerName: sq.speaker_display_name ?? null,
          role: sq.speaker_role ?? null,
          item: sq.decision_headline ?? null,
          text: sq.quote,
          date: sq.meeting_date ?? null,
          meeting: null,
          url: sq.jump_url ?? sq.video_url ?? null,
          startSeconds: sq.start_seconds ?? null,
        })
      }
    }
    for (const m of national.data?.items ?? []) {
      if (!m.state_code || !m.evidence) continue
      pushQuote(out, m.state_code, {
        place: [m.jurisdiction_name, m.state_code].filter(Boolean).join(', '),
        text: m.evidence,
        date: m.meeting_date ?? null,
        meeting: m.meeting_title ?? null,
        // #3077: no AI "where the public stood" line on the map's quotes (#3044).
        url: m.jump_url ?? m.video_url ?? null,
        videoId: m.video_id ?? null,
        startSeconds: m.start_seconds ?? null,
        // Only when the record attributes the quoted words to a person (#1124): "First L." and the recorded role.
        speakerName: m.speaker_display_name ?? null,
        role: m.speaker_role ?? null,
        summary: m.meeting_summary ?? null,
        analysisUrl: scopedMeetingHref(m.meeting_url, { state: stateCode ?? null, city: scope.city }),
        relatedBills: m.related_bills ?? null,
      })
    }
    // At city level (#1285) the city's state shows only that city's passages: label and quotes move together.
    if (scope.city && scope.stateCode) {
      const c = scope.city.toLowerCase()
      out.set(scope.stateCode, (out.get(scope.stateCode) ?? []).filter((x) => x.place.toLowerCase().startsWith(c)))
    }
    return out
  }, [national.data, speakers.data, stateCode, scope.city, scope.stateCode])
  // The map drills on its own (#2304): `map_state` is the state the map shows; the story keeps its scope, and its state's
  // story is a separate link (MapDrillBar). A click on a county shows what was said there; it never opens the story.
  const dcYears = useInsightYears(dcActive ? 'data-centers' : undefined, scope.stateCode ?? undefined)
  const dcHeatConcern = useInsightHeatConcern(dcActive ? 'data-centers' : undefined, scope.stateCode ?? undefined)
  const reads = useQuestionReads({ topic: dcActive ? 'data-centers' : '', subject: dcTopic, mapState: mapState ?? null, sp, setSp })
  // #2719: a drilled state is the page's place, so `scope` follows it; the way out of a drill is always the drill's own end,
  // which brings back the place the page had before.
  const mapOnly = mapDrill.state != null
  const mapToCountry = () => (scope.stateCode && !mapOnly ? applyPlace?.(null, null) : mapDrill.open(null))
  const showingDc = !resolving && !(candidate && hot.yoy) && !topicDef
  useHeroMap(
    showingDc
      ? (!mapState && national.isError) || topicStates.isError ? (
          <p className="text-sm text-stone-500">The map could not be loaded right now.</p>
        ) : (
          <HomeStoryMap
            topicId={topicId}
            mapState={mapState ?? null}
            onMapState={(code) => (code ? mapDrill.open(code) : mapToCountry())}
            bar={mapState ? <MapDrillBar county stateCode={mapState} onCountry={mapToCountry} storyHref={mapOnly ? storyHref('data-centers', mapState, 'screen=overview') : null} /> : null}
            {...buildTopicMapProps({
              slug: 'data-centers',
              subject: dcTopic,
              mapState: mapState ?? null,
              highlight: scope.stateCode ?? null,
              scopeCity: scope.stateCode && scope.stateCode === mapState ? asked.city ?? null : null,
              byState: topicStates.data?.states,
              quotes,
              cardSlot,
              kpiSlot,
              href: (code) => storyHref('data-centers', code, 'screen=overview'),
              reads,
              positions,
              insightExtras: { years: dcYears, ...dcHeatConcern },
              officialsTotal: dcFacts.data?.disagreement_meetings ?? null,
              onDrillStart: (code) => prefetchStoryScope(qc, 'data-centers', code, null, topicId),
              rows: { city: scope.stateCode === mapState ? asked.city ?? null : null, dataCenterStory: true },
            })}
          />
        )
      : undefined,
  )

  // What happens next (#1302). On a wide screen its facts sit in the story card's text column under Start, or in the drilled
  // card (#2518), so each shows once; the strip under the story is the phone's.
  const factsProps = {
    topic: story,
    subject: topicDef ? (CAPTION_COPY[story]?.topic ?? subjectWords(topicDef.subject)) : dcTopic,
    stateCode: stateCode ?? null,
    city: topicDef ? null : asked.city,
    label: topicDef ? (stateName ?? 'National') : storyScopeLabel(asked),
    dataCenterStory: !topicDef,
  }
  // #2857: every topic uses the compact KPI rows on a wide screen, as data centers does (#2712), so the hover card below them
  // stays in the first screen. The tall card grid pushed the playing video out of sight.
  // #3687: a drilled state has the rows from the first frame too, at the state's scope. Once the map draws the same rows in the
  // card slot below (#2631), these give way to them (HomeOutcomesScroller.css), so one set shows.
  const drilledElsewhere = mapState && mapState !== factsProps.stateCode
  const factsColumn = (
    <HomeKpiRows
      {...factsProps}
      {...(drilledElsewhere ? { stateCode: mapState, city: null, label: STATE_CODE_TO_NAME[mapState] ?? mapState } : {})}
      layout="grid"
    />
  )

  return (
    <section id="data-stories" aria-label="Data stories" className="home-stories" style={{ scrollMarginTop: 'var(--site-header-h, 104px)' }}>
      <div className="home-stories-inner">
        <div id="home-story-panel">
        {resolving ? (
          <div className="home-story-card" data-scope-level={scopeLevel} aria-busy={!resolveTimeout.timedOut || undefined} style={{ minHeight: 320 }}>
            <h2 className={RESOLVING_HEADLINE_CLASS}>{resolvingTitle}</h2>
            {resolveTimeout.timedOut ? (
              <LoadError
                what="this story"
                onRetry={() => {
                  resolveTimeout.reset()
                  void qc.invalidateQueries({ queryKey: ['topic-stories'] })
                  void qc.invalidateQueries({ queryKey: ['hot-topics'] })
                }}
              />
            ) : (
              <PanelSkeleton what="this story" minHeight={240} />
            )}
          </div>
        ) : (
        <div
          className="home-story-card"
          data-scope-level={scopeLevel}
          data-hero-topic={candidate && hot.yoy ? candidate.slug : undefined}
          data-hero-kind={candidate && hot.yoy ? 'meetings' : undefined}
        >
        {candidate && hot.yoy ? (
          <HomeCandidateTopicCard topic={candidate} yoy={hot.yoy} onPlaceApply={applyPlace} topicControl={topicControl} />
        ) : topicDef ? (
          <HomeTopicStoryCard def={topicDef} scope={asked} query={q} onPlaceApply={applyPlace} topicControl={topicControl} whatNext={factsColumn} />
        ) : (
          <HomeStoryCardBody
            textKey="data-centers"
            head={<>
            <StepUpScopeLine resolved={placeScope.resolved} countOnStrip={!phone && placeScope.resolved.level === 'state'} />
            {/* #3687: while the record loads, the neutral title shows (as on the topic cards), never a blank gap. */}
            {/* The place in the title is the place control (#1206): "[America ▾] has meetings whose records mention data centers." */}
            <HomeStoryTitle
              id="home-story-dc"
              className="font-display home-story-headline"
              ariaBusy={pending || undefined}
              style={heroTitleStyle(pending, phone ? 3 : 2)}
              caption={dcHero}
              topic={dcTopic}
              scope={scope}
              onPlaceApply={applyPlace}
              topicControl={topicControl}
            />
            </>}
            rest={<>
            {/* The subhead speaks only for the caption's scope (#1134): never a national claim on a place's page. */}
            {!pending && <HomeStorySubhead caption={dcCaption} topic={dcTopic} scope={scope} onPlaceApply={applyPlace} subhead={dcSubhead} />}
            {/* #3687: its room is held (two lines, or one on a wide screen's national card), so the map under it on a phone doesn't drop. */}
            {pending && (
              <div className="home-story-subhead is-pending ld-in" data-loading="" style={{ minHeight: phone || scope.stateCode ? '2lh' : '1lh' }}>
                <Bar width="92%" />
                {(phone || scope.stateCode) && <Bar width="60%" />}
              </div>
            )}
            {/* One sentence shows; the rest of the counts and the recordings line wait behind "How we counted". */}
            <BasisLine pending={pending} text={dcCaption.basis} className="home-story-basis" hideLead={!scope.stateCode || titleSaysCount || phoneHeadlineSaysCount || subheadSaysCount(dcSubhead, dcCaption.basis)} foldLead={!phone}>
              <CoverageLine scope={scope} className="home-story-coverage" />
            </BasisLine>
            {/* Next steps first (#1176): Start, Next story and the drill-down hint sit in the first screen. */}
            <div className="home-story-actions">
              <Link
                to={storyStartHref('data-centers', q)}
                onClick={() => track('select_content', { content_type: 'story_start', item_id: 'data-centers' })}
                className="home-story-start"
              >
                {storyStartLabel('data-centers', label)}{'\u00a0'}<span aria-hidden="true">→</span>
              </Link>
            </div>
            {/* #2631: the numbers card first, then the hover card (the slot) below it. */}
            {/* #2712 (owner): on the national page the facts are compact rows, like the drilled card, so the map leads. */}
            {/* #3107: the map's meeting counts first, at the top of the panel, national and drilled alike. */}
            {!phone && <HomeStoryKpiSlot slotRef={setKpiSlot} />}
            {!phone && factsColumn}
            <HomeStoryDrill
              slotRef={setCardSlot}
            />
            </>}
            map={null}
          />
        )}
        <HeroMapSlot />
        </div>
        )}
        </div>

        {/* Story -> what happens next (#1302): below the story and its map; Coming up first. It follows the place asked in
            the URL (each card says when that place has nothing and offers the wider view). Switch topics from the headline picker. */}
        {!candidate && !resolving && phone && (
        <HomeOutcomesScroller {...factsProps} />
        )}
        {/* #2835: open workforce grants for nonprofits, on the Jobs and workforce story only, below the numbers card. */}
        {/* #2838: who funds these nonprofits, once a state is picked. */}
        {topicDef && !candidate && !resolving && story === 'jobs-and-workforce' && stateCode && stateName && (
          <HomeWorkforceFunders stateCode={stateCode} stateName={stateName} />
        )}
        {topicDef && !candidate && !resolving && story === 'jobs-and-workforce' && <HomeNonprofitGrants />}
        {topicDef && !candidate && !resolving && story === 'jobs-and-workforce' && (
          <HomeBusinessPrograms stateCode={stateCode} stateName={stateName} />
        )}
      </div>
    </section>
  )
}
