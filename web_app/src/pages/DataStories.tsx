import { Link, useSearchParams } from 'react-router-dom'
import { useQueries } from '@tanstack/react-query'
import '../styles/folio.css'
import '../styles/stance.css'
import { fetchTopicCaptionFacts } from '../api/topics'
import InlineSkeleton from '../components/loading/InlineSkeleton'
import NeutralLineNote from '../components/NeutralLineNote'
import PageBreadcrumb, { type BreadcrumbItem } from '../components/PageBreadcrumb'
import SearchSection from '../components/search/SearchSection'
import StoryPicture, { PictureCredit } from '../components/StoryPicture'
import TopicThingCount from '../components/TopicThingCount'
import { storyStartHref } from '../utils/storyNav'
import { useTopicStories } from '../hooks/useTopicStories'
import { STATE_CODES } from '../lib/usStates'
import { scopeQuery, storyScopeLabel, type StoryScope } from '../utils/dataStory'
import { CENSUS_METRIC_GROUPS } from '../utils/censusMetricGroups'
import { DATA_EXPLORER_ENTRY } from '../utils/dataExplorerPaths'
import { HOUSE_STYLE } from '../utils/houseTheme'
import { PLAIN_NAMES } from '../utils/plainNames'
import { storyCardMeetings, storyFactsSlug, storyIndexCards } from '../utils/storyIndex'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { TOPIC_PICTURES } from '../utils/storyPictures'
import { TOPIC_THINGS } from '../utils/topicThings'
import { useDocumentTitle } from '../utils/useDocumentTitle'

/** The National page's tile order and the words on its links (owner's design, 2026-12-24). A topic not listed follows. */
const TILES: Record<string, { title?: string; action: string }> = {
  'data-centers': { action: 'Explore local decisions' },
  'license-plate-readers': { action: 'Check your state' },
  'homelessness-and-shelters': { title: 'Homelessness and shelter', action: 'Find shelter and services' },
  'short-term-rentals': { action: 'Explore rental rules' },
  'traffic-safety': { action: 'Explore road safety' },
  'jobs-and-workforce': { title: 'Jobs', action: 'Find public job services' },
  'access-to-health-care': { title: 'Health care', action: 'Find clinics and care' },
  entertainment: { title: 'Things to do', action: 'Find places to go' },
}
const TILE_ORDER = Object.keys(TILES)
const tileRank = (story?: string) => (story && TILE_ORDER.includes(story) ? TILE_ORDER.indexOf(story) : TILE_ORDER.length)

const MAP_MEASURES = new Set(CENSUS_METRIC_GROUPS.flatMap((g) => g.slugs)).size

const MORE_WAYS = [
  { title: 'Compare communities', to: '/where-towns-stand', line: 'How public speakers leaned on disputed local questions, place by place.' },
  { title: 'Decisions map', to: '/decisions-map', line: 'Decisions that have an address, on a street map.' },
  { title: 'State bills by topic', to: '/policy-map', line: 'How states are addressing topics through legislation.' },
  { title: 'All places', to: '/jurisdictions', line: 'Every city, county, state and school district on record.' },
] as const

const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * `/stories` (#1203, #5250): the National page, to the owner's design (2026-12-24). The Data Maps Explorer first, then one
 * picture tile per topic: its name, one real count of the thing itself (`TOPIC_THINGS`), who counted it, its meetings on
 * record and where the tile leads. The whole tile opens the topic. Topics with no meetings yet sit under "Coming soon".
 * The place is the URL's `?state=&city=`, named in the title and carried by every link.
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
  // Array.sort is stable, so topics without a place in the design keep the shared order, after the ones with one.
  const live = cards.filter((c) => c.status === 'live' && c.story).sort((a, b) => tileRank(a.story) - tileRank(b.story))
  const soon = cards.filter((c) => c.status !== 'live' || !c.story)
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
    <>
    <div className="folio stories-hub" style={HOUSE_STYLE}>
      <header className="stories-head">
        <PageBreadcrumb items={crumbs} testId="stories-crumbs" className="mb-1 text-sm text-stone-600" />
        {/* The scope label (CLAUDE.md): the place every card below is read for. */}
        <h1 className="stories-title" data-testid="stories-scope-title">
          {stateCode ? `Data Stories · ${label}` : 'Data Stories'}
        </h1>
        <p className="stories-sub">See what local governments are deciding, and find public help.</p>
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
      <article className="stories-pic is-map" aria-labelledby="stories-map-h">
        <img className="stories-pic-map" src="/images/us-income-map.webp" alt="" width={1000} height={622} loading="lazy" decoding="async" />
        <h2 className="stories-pic-title" id="stories-map-h">
          Data Maps Explorer
        </h2>
        <p className="stories-count">
          <span className="stories-count-num">{MAP_MEASURES}</span>
          <span className="stories-count-words">census measures, such as household income</span>
          <span className="stories-count-source">U.S. Census Bureau</span>
        </p>
        <div className="stories-pic-foot">
          <Link className="stories-pic-link" to={DATA_EXPLORER_ENTRY} data-testid="stories-map-link">
            Map your state <span aria-hidden="true">→</span>
          </Link>
        </div>
      </article>

      <ul className="stories-grid" data-testid="stories-index">
        {live.map((card) => {
          const story = card.story!
          const headingId = `story-card-${card.key}`
          const fq = factsFor(storyFactsSlug(card))
          const meetings = storyCardMeetings(fq?.data, scope)
          const thing = TOPIC_THINGS[story]
          const title = TILES[story]?.title ?? card.title
          return (
            <li key={card.key} data-story-card={card.key} data-status="live">
              <article className="stories-pic" aria-labelledby={headingId}>
                <StoryPicture name={TOPIC_PICTURES[story] ?? 'public-meeting'} className="stories-pic-photo" sizes="(min-width: 1100px) 280px, (min-width: 640px) 50vw, 100vw" />
                <h2 className="stories-pic-title" id={headingId}>
                  {title}
                </h2>
                {thing ? (
                  <TopicThingCount thing={thing} stateCode={stateCode} stateName={stateName} blurb={card.blurb} />
                ) : (
                  <p className="stance-lede">{card.blurb}</p>
                )}
                <div className="stories-pic-foot">
                  <p className="stories-pic-meetings">
                    {fq?.isPending ? (
                      <InlineSkeleton width="14ch" />
                    ) : meetings != null ? (
                      <span data-testid="story-card-meetings">
                        {fmt(meetings)} {meetings === 1 ? 'meeting' : 'meetings'}
                        {stateCode ? ` in ${label}` : ''}
                      </span>
                    ) : fq?.isSuccess ? (
                      `No meetings on record${stateCode ? ` in ${label}` : ' yet'}`
                    ) : (
                      'The meeting count could not be loaded'
                    )}
                  </p>
                  {/* The link covers the whole tile, so one tap anywhere opens the topic. */}
                  <Link className="stories-pic-link" to={storyStartHref(story, q)} aria-label={`${title}: ${TILES[story]?.action ?? 'Explore local decisions'}`}>
                    {TILES[story]?.action ?? 'Explore local decisions'} <span aria-hidden="true">→</span>
                  </Link>
                </div>
              </article>
            </li>
          )
        })}
      </ul>

      {soon.length > 0 && (
        <section aria-labelledby="stories-soon-h">
          <h2 className="stories-h2" id="stories-soon-h">
            Coming soon
          </h2>
          <ul className="stories-grid">
            {soon.map((card) => (
              <li key={card.key} className="stories-plain is-soon" data-story-card={card.key} data-status="soon">
                <h3>{card.title}</h3>
                <p>{card.blurb}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
      {/* Topics fold into Data stories (owner, 2026-12-18, #4588): the full topic list is reached from here, for this place. */}
      <p className="stories-all" data-testid="stories-all-topics">
        <Link to={`/browse-topics${q}`}>
          {PLAIN_NAMES.allTopics}
          {label === 'National' ? '' : ` in ${label}`} <span aria-hidden="true">→</span>
        </Link>
      </p>

      <section aria-labelledby="stories-more-h">
        <h2 className="stories-h2" id="stories-more-h">
          More ways to look across the country
        </h2>
        <ul className="stories-grid">
          {MORE_WAYS.map((m) => (
            <li key={m.to} className="stories-plain">
              <h3>
                <Link to={m.to}>{m.title}</Link>
              </h3>
              <p>{m.line}</p>
            </li>
          ))}
        </ul>
      </section>

      <p className="stories-credit">
        The map picture shows median household income by state for 2024, from the Census Bureau’s American Community Survey. Other
        pictures: <PictureCredit plural />.
      </p>
      <NeutralLineNote className="stories-credit" />
    </div>
    {/* #5277: the page ends with search, for the page's place. */}
    <div className="mx-auto w-full max-w-6xl px-4 pb-6 sm:px-6">
      <SearchSection boxOnly />
    </div>
    </>
  )
}
