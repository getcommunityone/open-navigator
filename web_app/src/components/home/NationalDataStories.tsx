import { Link } from 'react-router-dom'
import { useQueries, useQuery } from '@tanstack/react-query'
import '../../styles/folio.css'
import '../../styles/stance.css'
import '../../styles/nationalTiles.css'
import { fetchTopicCaptionFacts } from '../../api/topics'
import InlineSkeleton from '../loading/InlineSkeleton'
import StoryPicture, { PictureCredit } from '../StoryPicture'
import TopicThingCount from '../TopicThingCount'
import HowCalculated from '../stance/HowCalculated'
import { storyStartHref } from '../../utils/storyNav'
import { useTopicStories } from '../../hooks/useTopicStories'
import type { StoryScope } from '../../utils/dataStory'
import api from '../../lib/api'
import { CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS } from '../../utils/censusDataDictionary'
import { fetchStaticJson } from '../../utils/fetchStaticJson'
import { MEETING_TOPICS } from '../../utils/meetingTopics'
import { DATA_EXPLORER_ENTRY } from '../../utils/dataExplorerPaths'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { storyCardMeetings, storyFactsSlug, storyIndexCards } from '../../utils/storyIndex'
import { TOPIC_PICTURES } from '../../utils/storyPictures'
import { TOPIC_THINGS } from '../../utils/topicThings'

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

/** Location layers the explorer's panel lists besides its measures and questions (camera locations). */
const MAP_LAYERS = 1

/** What the Data Maps Explorer's panel offers, counted from the panel's own sources; null until both have answered. */
function useExplorerMapCount() {
  const manifest = useQuery({
    queryKey: ['census-map-manifest'],
    queryFn: () => fetchStaticJson<{ metrics: { slug: string }[] }>('/data/census-map/manifest.json'),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const counts = useQuery({
    queryKey: ['topic-question-counts'],
    queryFn: async (): Promise<Record<string, number>> => (await api.get('/topics/question-counts')).data,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  if (!manifest.data?.metrics || !counts.data) return null
  const census = manifest.data.metrics.filter((m) => !CENSUS_EXPLORER_HIDDEN_METRIC_SLUGS.has(m.slug)).length
  const questions = MEETING_TOPICS.reduce((n, t) => n + (counts.data[t.slug] ?? 0), 0)
  return { census, questions, total: census + questions + MAP_LAYERS }
}

const MORE_WAYS = [
  { title: 'Compare communities', to: '/where-towns-stand', line: 'How public speakers leaned on disputed local questions, place by place.' },
  { title: 'Decisions map', to: '/decisions-map', line: 'Decisions that have an address, on a street map.' },
  { title: 'State bills by topic', to: '/policy-map', line: 'How states are addressing topics through legislation.' },
  { title: 'All places', to: '/jurisdictions', line: 'Every city, county, state and school district on record.' },
] as const

const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * The National section of home (#5385, owner's design 2026-12-25): the Data Maps Explorer first, then one picture tile per
 * topic with one real count of the thing itself (`TOPIC_THINGS`), who counted it and its meetings on record. Always
 * nationwide, whatever place the address carries. `/stories` keeps its own page.
 */
export default function NationalDataStories() {
  const scope: StoryScope = { stateCode: undefined, stateName: null, city: null }
  const q = ''

  const mapCount = useExplorerMapCount()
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
      queryKey: ['caption-facts', slug, '', ''],
      queryFn: () => fetchTopicCaptionFacts(slug, undefined, null),
      staleTime: 5 * 60_000,
      retry: 1,
    })),
  })
  const factsFor = (slug: string | null) => (slug ? factsQ[slugs.indexOf(slug)] : undefined)

  return (
    <div className="folio ntiles-hub" style={HOUSE_STYLE}>
      <header className="ntiles-head">
        <h2 className="ntiles-title" data-testid="stories-scope-title">
          Data Stories
        </h2>
        <p className="ntiles-sub">See what local governments are deciding, and find public help.</p>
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
      <article className="ntiles-pic is-map" aria-labelledby="ntiles-map-h">
        <img className="ntiles-pic-map" src="/images/us-income-map.webp" alt="" width={1000} height={622} loading="lazy" decoding="async" />
        <h2 className="ntiles-pic-title" id="ntiles-map-h">
          Data Maps Explorer
        </h2>
        {mapCount ? (
          <p className="ntiles-count">
            <span className="ntiles-count-num">{mapCount.total}</span>
            <span className="ntiles-count-words">things to map</span>
            {/* Plain words up front, the breakdown and sources behind the ⓘ (#2708). */}
            <span className="ntiles-count-how">
              <HowCalculated
                caption={{
                  basis: `${mapCount.census} measures from the U.S. Census Bureau, ${mapCount.questions} questions from public meetings, and camera locations from OpenStreetMap and DeFlock.`,
                }}
              />
            </span>
            <span className="ntiles-count-source">Census, public meetings and cameras</span>
          </p>
        ) : (
          <p className="ntiles-count">
            <span className="ntiles-count-words">Map income, meeting questions and more</span>
          </p>
        )}
        <div className="ntiles-pic-foot">
          <Link className="ntiles-pic-link" to={DATA_EXPLORER_ENTRY} data-testid="stories-map-link">
            Map your state <span aria-hidden="true">→</span>
          </Link>
        </div>
      </article>

      <ul className="ntiles-grid" data-testid="stories-index">
        {live.map((card) => {
          const story = card.story!
          const headingId = `story-card-${card.key}`
          const fq = factsFor(storyFactsSlug(card))
          const meetings = storyCardMeetings(fq?.data, scope)
          const thing = TOPIC_THINGS[story]
          const title = TILES[story]?.title ?? card.title
          return (
            <li key={card.key} data-story-card={card.key} data-status="live">
              <article className="ntiles-pic" aria-labelledby={headingId}>
                <StoryPicture name={TOPIC_PICTURES[story] ?? 'public-meeting'} className="ntiles-pic-photo" sizes="(min-width: 1100px) 280px, (min-width: 640px) 50vw, 100vw" />
                <h2 className="ntiles-pic-title" id={headingId}>
                  {title}
                </h2>
                {thing ? (
                  <TopicThingCount thing={thing} stateName={null} blurb={card.blurb} />
                ) : (
                  <p className="stance-lede">{card.blurb}</p>
                )}
                <div className="ntiles-pic-foot">
                  <p className="ntiles-pic-meetings">
                    {fq?.isPending ? (
                      <InlineSkeleton width="14ch" />
                    ) : meetings != null ? (
                      <span data-testid="story-card-meetings">
                        {fmt(meetings)} {meetings === 1 ? 'meeting' : 'meetings'}
                      </span>
                    ) : fq?.isSuccess ? (
                      'No meetings on record yet'
                    ) : (
                      'The meeting count could not be loaded'
                    )}
                  </p>
                  {/* The link covers the whole tile, so one tap anywhere opens the topic. */}
                  <Link className="ntiles-pic-link" to={storyStartHref(story, q)} aria-label={`${title}: ${TILES[story]?.action ?? 'Explore local decisions'}`}>
                    {TILES[story]?.action ?? 'Explore local decisions'} <span aria-hidden="true">→</span>
                  </Link>
                </div>
              </article>
            </li>
          )
        })}
      </ul>

      {soon.length > 0 && (
        <section aria-labelledby="ntiles-soon-h">
          <h2 className="ntiles-h2" id="ntiles-soon-h">
            Coming soon
          </h2>
          <ul className="ntiles-grid">
            {soon.map((card) => (
              <li key={card.key} className="ntiles-plain is-soon" data-story-card={card.key} data-status="soon">
                <h3>{card.title}</h3>
                <p>{card.blurb}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
      {/* Topics fold into Data stories (owner, 2026-12-18, #4588): the full topic list is reached from here, for this place. */}
      <p className="ntiles-all" data-testid="stories-all-topics">
        <Link to="/browse-topics">
          {PLAIN_NAMES.allTopics} <span aria-hidden="true">→</span>
        </Link>
      </p>

      <section aria-labelledby="ntiles-more-h">
        <h2 className="ntiles-h2" id="ntiles-more-h">
          More ways to look across the country
        </h2>
        <ul className="ntiles-grid">
          {MORE_WAYS.map((m) => (
            <li key={m.to} className="ntiles-plain">
              <h3>
                <Link to={m.to}>{m.title}</Link>
              </h3>
              <p>{m.line}</p>
            </li>
          ))}
        </ul>
      </section>

      <p className="ntiles-credit">
        The map picture shows median household income by state for 2024, from the Census Bureau’s American Community Survey. Other
        pictures: <PictureCredit plural />.
      </p>
    </div>
  )
}
