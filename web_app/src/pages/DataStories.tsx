import { useCallback, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQueries, useQuery } from '@tanstack/react-query'
import '../styles/folio.css'
import '../styles/stance.css'
import '../styles/stories-option-b.css'
import { fetchTopicCaptionFacts } from '../api/topics'
import { fetchTopicTimeline } from '../api/topicTimeline'
import { fetchTopicsYoy } from '../api/topicsYoy'
import type { DataCenterPositionsResponse } from '../api/dataCenters'
import NeutralLineNote from '../components/NeutralLineNote'
import PlaceControl from '../components/stance/PlaceControl'
import PositionsBlock from '../components/stance/PositionsBlock'
import StatRow from '../components/stance/StatRow'
import { useStoryData } from '../components/stance/useStoryData'
import LeadTopicChart from '../components/stories/LeadTopicChart'
import TopicPreviewCard from '../components/stories/TopicPreviewCard'
import { useTopicStories } from '../hooks/useTopicStories'
import { STATE_CODES } from '../lib/usStates'
import {
  positionFigures,
  positionsLoaded,
  scopeQuery,
  statsScopeNote,
  storyPlaceDisplay,
  storyScopeLabel,
  storyStats,
  type StoryScope,
} from '../utils/dataStory'
import { HOUSE_STYLE } from '../utils/houseTheme'
import { PLAIN_NAMES } from '../utils/plainNames'
import { pickDefaultLeadSlug, yoyMatchesScope } from '../utils/storiesChart'
import { storyFactsSlug, storyIndexCards } from '../utils/storyIndex'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import type { ChartKey } from '../utils/stanceGame'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { MAP_STATE_PARAM } from '../utils/mapDrill'

/** The datasets behind the data-center counts row. */
const COUNT_CHARTS: ChartKey[] = ['meeting-mentions', 'agenda-items', 'sites', 'job-claims', 'projects']
/** Everything the data-center detail reads: who spoke up leads, the volume counts follow. */
const DC_CHARTS: ChartKey[] = ['positions', ...COUNT_CHARTS]

/**
 * `/stories` (#1203): every data story, in the home Browse topics strip's order (Data centers first). A lead chart shows the
 * yearly share of recorded meetings for the chosen topic (the most discussed one by default, `?topic=<slug>`), and each live
 * card previews its own share and opens its story; a topic with no meetings yet reads "Coming soon". Shares follow the floor
 * of 20 recorded and 3 topic meetings (CLAUDE.md, "Trends Are Shares"). The place is the URL's `?state=&city=`.
 */
export default function DataStories() {
  const [sp, setSp] = useSearchParams()
  const rawState = (sp.get('state') ?? '').trim().toUpperCase()
  const stateCode = STATE_CODES.includes(rawState) ? rawState : undefined
  const stateName = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null
  const city = stateCode ? (sp.get('city') ?? '').trim() || null : null
  const scope: StoryScope = useMemo(() => ({ stateCode, stateName, city }), [stateCode, stateName, city])
  const leadRef = useRef<HTMLDivElement>(null)
  const label = storyScopeLabel(scope)
  const q = scopeQuery(scope)
  useDocumentTitle(stateCode ? `All data stories · ${city ? `${city}, ${stateCode}` : stateName}` : 'All data stories')
  const [placeOpen, setPlaceOpen] = useState(false)

  const applyPlace = useCallback(
    (code: string | null, community: string | null) => {
      setSp(
        (prev) => {
          const next = new URLSearchParams(prev)
          if (code) next.set('state', code)
          else next.delete('state')
          if (code && community) next.set('city', community)
          else next.delete('city')
          // #2337: a new place resets the map's own drill (#2304), so the map follows the place.
          next.delete(MAP_STATE_PARAM)
          return next
        },
        { replace: true },
      )
    },
    [setSp],
  )

  const { topics, pending: catalogPending, failed: catalogFailed } = useTopicStories()
  // Until the catalog answers (or when it fails) whether a topic is live is unknown: list only the stories known to be live
  // (data centers) rather than calling every other topic "coming soon".
  const cards = storyIndexCards(topics).filter((c) => topics || c.status === 'live')
  const live = cards.filter((c) => c.status === 'live')
  // One caption-facts query per live card's slug, keyed like the home strip's so the two share the cache.
  const slugs = [...new Set(live.map(storyFactsSlug).filter((s): s is string => Boolean(s)))]
  const factsQ = useQueries({
    queries: slugs.map((slug) => ({
      queryKey: ['caption-facts', slug, stateCode ?? '', city ?? ''],
      queryFn: () => fetchTopicCaptionFacts(slug, stateCode, city),
      staleTime: 5 * 60_000,
      retry: 1,
    })),
  })
  const factsFor = (slug: string | null) => (slug ? factsQ[slugs.indexOf(slug)]?.data : undefined)

  // Freshness date and scope counts for the charts.
  const yoyQ = useQuery({
    queryKey: ['topics-yoy', 'curated', stateCode ?? '', city ?? ''],
    queryFn: () => fetchTopicsYoy(stateCode, city, 'curated'),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const yoy = yoyMatchesScope(yoyQ.data, scope) ? yoyQ.data : undefined

  // Yearly share timelines, keyed like TimelineChart so a story page opens with its chart already loaded.
  const storySlugs = [...new Set(live.map((c) => c.story).filter((s): s is string => Boolean(s)))]
  const timelinesQ = useQueries({
    queries: storySlugs.map((slug) => ({
      queryKey: ['topic-timeline', slug, stateCode ?? 'national', city ?? ''],
      queryFn: () => fetchTopicTimeline(slug, stateCode, city ?? undefined),
      staleTime: 5 * 60_000,
      retry: 1,
    })),
  })
  const timelineFor = (slug: string) => timelinesQ[storySlugs.indexOf(slug)]

  const factsBySlug = new Map(slugs.map((slug, i) => [slug, factsQ[i]?.data]))
  const defaultLeadSlug = pickDefaultLeadSlug({ liveCards: live, topics, factsBySlug, yoy, scope })
  const requested = (sp.get('topic') ?? '').trim().toLowerCase()
  const lead =
    live.find((c) => c.story === requested) ?? live.find((c) => c.story === defaultLeadSlug) ?? live.find((c) => c.story)
  const leadTimeline = lead?.story ? timelineFor(lead.story) : undefined

  const showInChart = (slug: string) => {
    setSp(
      (prev) => {
        const next = new URLSearchParams(prev)
        next.set('topic', slug)
        return next
      },
      { replace: true },
    )
    leadRef.current?.scrollIntoView?.({ block: 'start' })
  }

  return (
    <div className="folio stories-hub" style={HOUSE_STYLE}>
      <header className="stories-head">
        <p className="folio-eyebrow">Data stories</p>
        {/* The scope label (CLAUDE.md): the place every card below is read for. */}
        <h1 className="stories-title" data-testid="stories-scope-title">
          All data stories · {label}
        </h1>
        <div className="stories-scope">
          <p className="stance-scope" data-testid="stance-scope">
            Showing: <b>{label}</b>
            {city && stateName && (
              <button type="button" className="folio-link-btn" onClick={() => applyPlace(stateCode ?? null, null)}>
                All of {stateName}
              </button>
            )}
            {stateName && (
              <button type="button" className="folio-link-btn" onClick={() => applyPlace(null, null)}>
                National
              </button>
            )}
          </p>
          <PlaceControl
            display={storyPlaceDisplay(scope)}
            stateCode={stateCode}
            city={city}
            open={placeOpen}
            onOpenChange={setPlaceOpen}
            onApply={applyPlace}
          />
        </div>
        {catalogFailed && (
          <p className="stance-note" role="status">
            The list of topic stories could not be loaded right now, so only the data center story is shown.
          </p>
        )}
        {catalogPending && (
          <p className="folio-muted" role="status">
            Loading the topic stories…
          </p>
        )}
      </header>

      {lead && (
        <div ref={leadRef} className="sb-wrap sb-lead-anchor">
          <LeadTopicChart
            card={lead}
            scope={scope}
            scopeQuery={q}
            timeline={leadTimeline?.data}
            timelinePending={leadTimeline?.isPending ?? true}
            timelineError={leadTimeline?.isError ?? false}
            onRetryTimeline={() => void leadTimeline?.refetch()}
            facts={factsFor(storyFactsSlug(lead))}
            yoy={yoy}
            isMostDiscussed={lead.story === defaultLeadSlug}
          />
        </div>
      )}

      <ul className="sb-wrap sb-grid" data-testid="stories-index">
        {cards.map((card) => {
          const headingId = `story-card-${card.key}`
          if (card.status !== 'live' || !card.story) {
            return (
              <li key={card.key} data-story-card={card.key} data-status="soon" className="sb-card-item">
                <article className="sb-card is-soon" aria-labelledby={headingId}>
                  <h2 className="sb-card-headline" id={headingId}>
                    {card.title}
                  </h2>
                  <p className="sb-card-fact">{card.blurb}</p>
                  <p className="sb-card-source">Coming soon</p>
                </article>
              </li>
            )
          }
          const timeline = timelineFor(card.story)
          return (
            <TopicPreviewCard
              key={card.key}
              card={card}
              scope={scope}
              scopeQuery={q}
              timeline={timeline?.data}
              timelinePending={timeline?.isPending ?? true}
              timelineError={timeline?.isError ?? false}
              facts={factsFor(storyFactsSlug(card))}
              yoy={yoy}
              isLead={card.key === lead?.key}
              onSelectLead={showInChart}
            >
              {card.story === 'data-centers' && <DataCenterDetail scope={scope} label={label} />}
            </TopicPreviewCard>
          )
        })}
      </ul>
      {/* Topics fold into Data stories (owner, 2026-12-18, #4588): the full topic list is reached from here, for this place. */}
      <p className="stance-note" data-testid="stories-all-topics">
        <Link to={`/browse-topics${q}`}>
          {PLAIN_NAMES.allTopics}
          {label === 'National' ? '' : ` in ${label}`} <span aria-hidden="true">→</span>
        </Link>
      </p>
      <NeutralLineNote className="stance-note" />
    </div>
  )
}

/**
 * The data center story's record at a glance (the former hub's counts row and Who spoke for and against), kept as the Data
 * centers card's detail. Loaded only when opened, so the index stays light.
 */
function DataCenterDetail({ scope, label }: { scope: StoryScope; label: string }) {
  const [open, setOpen] = useState(false)
  return (
    <details className="stories-detail" onToggle={(e) => setOpen((e.currentTarget as HTMLDetailsElement).open)}>
      <summary>What the data center records cover</summary>
      {open && <DataCenterRecord scope={scope} label={label} />}
    </details>
  )
}

function DataCenterRecord({ scope, label }: { scope: StoryScope; label: string }) {
  const { data, status, refetch } = useStoryData(scope.stateCode, scope.city, DC_CHARTS)
  const states = COUNT_CHARTS.map((k) => status[k] ?? 'loading')
  const loading = states.some((s) => s === 'loading')
  const allFailed = states.every((s) => s === 'error')
  const stats = storyStats(data, scope, status)
  const positions = data.positions as DataCenterPositionsResponse | null | undefined
  // Only when real figures are in, never the empty "not loaded yet" filler (#962).
  const showVoices =
    (status.positions ?? 'loading') === 'ready' && Boolean(positionFigures(positions) && positionsLoaded(positions))
  const countsLabel = scope.stateName ? `What the data center records cover: ${label}` : 'What the data center records cover'
  return (
    <div className="stories-detail-body">
      {loading ? (
        <p className="folio-muted" role="status">
          Loading counts…
        </p>
      ) : allFailed ? (
        <div className="stance-nodata" role="status">
          <p>The counts could not be loaded right now.</p>
          <button type="button" className="folio-btn" onClick={() => COUNT_CHARTS.forEach((k) => refetch(k))}>
            Try again
          </button>
        </div>
      ) : stats.length > 0 ? (
        <>
          <StatRow stats={stats} label={countsLabel} scope={scope} />
          {scope.stateName ? <p className="stance-note">{statsScopeNote(stats, scope)}</p> : null}
        </>
      ) : (
        <p className="stance-nodata" role="status">
          No data available for this place.
        </p>
      )}
      {showVoices && (
        <section className="stories-voices" aria-labelledby="story-voices-h">
          <h3 className="stories-voices-title" id="story-voices-h">
            Who spoke for and against
          </h3>
          <PositionsBlock data={positions} status={status.positions ?? 'ready'} scope={scope} labelledBy="story-voices-h" />
        </section>
      )}
    </div>
  )
}
