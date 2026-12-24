import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQueries } from '@tanstack/react-query'
import '../styles/folio.css'
import '../styles/stance.css'
import { fetchTopicCaptionFacts } from '../api/topics'
import type { DataCenterPositionsResponse } from '../api/dataCenters'
import InlineSkeleton from '../components/loading/InlineSkeleton'
import NeutralLineNote from '../components/NeutralLineNote'
import PageBreadcrumb, { type BreadcrumbItem } from '../components/PageBreadcrumb'
import TopicThingCount from '../components/TopicThingCount'
import PositionsBlock from '../components/stance/PositionsBlock'
import StatRow from '../components/stance/StatRow'
import { useStoryData } from '../components/stance/useStoryData'
import { storyStartHref } from '../utils/storyNav'
import { useTopicStories } from '../hooks/useTopicStories'
import { STATE_CODES } from '../lib/usStates'
import {
  positionFigures,
  positionsLoaded,
  scopeQuery,
  statsScopeNote,
  storyScopeLabel,
  storyStats,
  type StoryScope,
} from '../utils/dataStory'
import { DATA_EXPLORER_ENTRY } from '../utils/dataExplorerPaths'
import { HOUSE_STYLE } from '../utils/houseTheme'
import { PLAIN_NAMES } from '../utils/plainNames'
import { storyCardMeetings, storyFactsSlug, storyIndexCards } from '../utils/storyIndex'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { TOPIC_THINGS } from '../utils/topicThings'
import type { ChartKey } from '../utils/stanceGame'
import { useDocumentTitle } from '../utils/useDocumentTitle'

/** The datasets behind the data-center counts row. */
const COUNT_CHARTS: ChartKey[] = ['meeting-mentions', 'agenda-items', 'sites', 'job-claims', 'projects']
/** Everything the data-center detail reads: who spoke up leads, the volume counts follow. */
const DC_CHARTS: ChartKey[] = ['positions', ...COUNT_CHARTS]

const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * `/stories` (#1203, #5250): the National page. The Data Maps Explorer first, then one simple tile per topic, in the home
 * Browse topics strip's order (Data centers first): its name, one real count of the thing itself (`TOPIC_THINGS`) and a
 * small line with its meetings on record. The whole tile opens the topic. A topic with no meetings yet reads "Coming soon".
 * The place is the URL's `?state=&city=`, named in the header and carried by every link.
 */
export default function DataStories() {
  const [sp] = useSearchParams()
  const rawState = (sp.get('state') ?? '').trim().toUpperCase()
  const stateCode = STATE_CODES.includes(rawState) ? rawState : undefined
  const stateName = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null
  const city = stateCode ? (sp.get('city') ?? '').trim() || null : null
  const scope: StoryScope = { stateCode, stateName, city }
  const label = storyScopeLabel(scope)
  const q = scopeQuery(scope)
  useDocumentTitle(stateCode ? `Data Stories · ${city ? `${city}, ${stateCode}` : stateName}` : 'Data Stories')

  // Uniform Home › Data Stories › <State> › <City> breadcrumb (section named as in the top nav, #5166) (#5177): replaces the unlinked eyebrow and duplicate inline
  // scope bar while keeping one-click city → state → national broadening (web_app/CLAUDE.md scope rule).
  const crumbs: BreadcrumbItem[] = [
    { label: 'Home', to: `/${q}` },
    ...(stateCode && stateName
      ? [
          { label: 'Data Stories', to: '/stories' },
          ...(city
            ? [
                { label: stateName, to: `/stories?state=${encodeURIComponent(stateCode)}` },
                { label: city },
              ]
            : [{ label: stateName }]),
        ]
      : [{ label: 'Data Stories' }]),
  ]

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
  const factsFor = (slug: string | null) => (slug ? factsQ[slugs.indexOf(slug)] : undefined)

  return (
    <div className="folio stories-hub" style={HOUSE_STYLE}>
      <header className="stories-head">
        <PageBreadcrumb items={crumbs} testId="stories-crumbs" className="mb-1 text-sm text-stone-600" />
        {/* The scope label (CLAUDE.md): the place every card below is read for. */}
        <h1 className="stories-title" data-testid="stories-scope-title">
          Data Stories · {label}
        </h1>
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

      {/* The map comes first (#5250). It sets its own geography, so no place is carried. */}
      <article className="stories-card stories-tile stories-map-tile" aria-labelledby="stories-map-h">
        <h2 className="stories-tile-title" id="stories-map-h">
          Data Maps Explorer
        </h2>
        <p className="stance-lede">Income, housing, health insurance and more, by state, county and place.</p>
        <p className="stories-map">
          <Link className="stories-tile-link" to={DATA_EXPLORER_ENTRY} data-testid="stories-map-link">
            Explore the map <span aria-hidden="true">→</span>
          </Link>
        </p>
      </article>

      <ul className="stories-list" data-testid="stories-index">
        {cards.map((card) => {
          const headingId = `story-card-${card.key}`
          if (card.status !== 'live' || !card.story) {
            return (
              <li key={card.key} data-story-card={card.key} data-status="soon">
                <article className="stories-card stories-tile is-soon" aria-labelledby={headingId}>
                  <h2 className="stories-tile-title" id={headingId}>
                    {card.title}
                  </h2>
                  <p className="stance-lede">{card.blurb}</p>
                  <p className="stance-note">Coming soon</p>
                </article>
              </li>
            )
          }
          const fq = factsFor(storyFactsSlug(card))
          const meetings = storyCardMeetings(fq?.data, scope)
          const thing = TOPIC_THINGS[card.story]
          return (
            <li key={card.key} data-story-card={card.key} data-status="live">
              <article className="stories-card stories-tile" aria-labelledby={headingId}>
                <h2 className="stories-tile-title" id={headingId}>
                  {/* The link covers the whole tile (.stories-tile-link), so one tap anywhere opens the topic. */}
                  <Link className="stories-tile-link" to={storyStartHref(card.story, q)}>
                    {card.title}
                  </Link>
                </h2>
                {thing ? (
                  <TopicThingCount thing={thing} stateCode={stateCode} stateName={stateName} blurb={card.blurb} />
                ) : (
                  <p className="stance-lede">{card.blurb}</p>
                )}
                <p className="stories-meetings">
                  {fq?.isPending ? (
                    <InlineSkeleton width="14ch" />
                  ) : meetings != null ? (
                    <span data-testid="story-card-meetings">
                      {fmt(meetings)} {meetings === 1 ? 'meeting' : 'meetings'} on record{label === 'National' ? ' nationally' : ` in ${label}`}
                    </span>
                  ) : fq?.isSuccess ? (
                    `No meetings on record${label === 'National' ? ' yet' : ` in ${label}`}`
                  ) : (
                    'The meeting count could not be loaded'
                  )}
                </p>
              </article>
            </li>
          )
        })}
      </ul>
      <DataCenterDetail scope={scope} label={label} />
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
 * The data center story's record at a glance (the former hub's counts row and Who spoke for and against), kept under the
 * tiles. Loaded only when opened, so the index stays light.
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
