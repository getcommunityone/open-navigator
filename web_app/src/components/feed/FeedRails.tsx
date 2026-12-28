// The feed's side columns: the reader's place and follows on the left, topics to follow on the right. The follow buttons
// are the site's own (#3569), so a follow here is the same follow as on a story or town page.
import { Link } from 'react-router-dom'
import type { LiveStory } from '../../utils/storyNav'
import { townSearchPlace } from '../../utils/searchSection'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { townPath } from '../../utils/townPaths'
import FindMyTown from '../home/FindMyTown'
import type { HomeTown } from '../home/HomeHero'
import FollowTargetButton from '../FollowTargetButton'
import InlineSkeleton from '../loading/InlineSkeleton'
import type { ReaderFollows } from './useReaderFollows'

const card = 'rounded-2xl border border-stone-200 bg-white p-4'
const heading = 'font-display text-lg font-bold text-stone-900'
const link = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline'

/**
 * The reader's place (#5474): the box to find a town, or the town with its Follow button first, then its links. It is the
 * first card on a phone and the head of the left column on a computer.
 */
export function YourPlace({ town, reader }: { town: HomeTown | null; reader: ReaderFollows }) {
  const places = reader.follows.filter((f) => f.target_type === 'place')
  const query = town ? `?${new URLSearchParams({ state: town.stateCode, city: town.name })}` : ''
  const label = town ? townSearchPlace(town, null).label : ''
  return (
    <section id="town" className={card} aria-labelledby="feed-place-h" style={{ scrollMarginTop: 'var(--site-header-h, 104px)' }}>
      <h2 id="feed-place-h" className={heading}>Your place</h2>
      {town ? (
        <>
          <p className="mt-1 font-semibold text-stone-900">{label}</p>
          {/* Follow comes first, before the links (#5474). A town already followed is in the list below. */}
          {town.id && !places.some((p) => p.target_id === town.id) && (
            <div className="mt-2" data-testid="home-follow-town">
              <FollowTargetButton targetType="place" targetId={town.id} name={town.name} stateCode={town.stateCode} showCount={false} />
            </div>
          )}
          <div className="flex flex-col items-start">
            <Link to={`/${query}`} className={link}>Show its meetings here</Link>
            <Link to={town.id ? townPath(town.id) : `/your-town${query}`} className={link}>Open {town.name}&apos;s page</Link>
            <button type="button" className={link} onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}>
              Change town
            </button>
          </div>
        </>
      ) : (
        <div className="mt-2" data-testid="home-find-town">
          <FindMyTown stacked />
        </div>
      )}
      {places.length > 0 && (
        <ul className="mt-3 list-none space-y-2 border-t border-stone-200 p-0 pt-3" aria-label="Places you follow">
          {places.map((p) => (
            <li key={p.target_id} className="flex flex-wrap items-center justify-between gap-2">
              {p.url ? <Link to={p.url} className={link}>{p.label ?? 'A place you follow'}</Link> : <span>{p.label ?? 'A place you follow'}</span>}
              <FollowTargetButton targetType="place" targetId={p.target_id} name={p.label} showCount={false} compact following emailSwitch={false} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** The topics the reader follows, each with its switch. */
export function FollowedTopics({ reader, titles }: { reader: ReaderFollows; titles: ReadonlyMap<string, string> }) {
  const topics = reader.follows.filter((f) => f.target_type === 'topic')
  return (
    <section className={card} aria-labelledby="feed-topics-h" data-testid="followed-topics">
      <h2 id="feed-topics-h" className={heading}>Topics you follow</h2>
      {reader.failed ? (
        <p role="alert" className="mt-1 text-sm text-red-700">Your follows could not be loaded right now.</p>
      ) : reader.pending ? (
        <p className="mt-1"><InlineSkeleton width="18ch" /></p>
      ) : topics.length === 0 ? (
        <p className="mt-1 text-sm text-stone-600">
          {reader.signedIn ? 'You don’t follow a topic yet.' : 'Follow a topic to build your feed. You’ll be asked to sign in.'}
        </p>
      ) : (
        <ul className="mt-2 list-none space-y-3 p-0">
          {topics.map((t) => {
            const name = titles.get(t.target_id) ?? t.label ?? t.target_id
            return (
              <li key={t.target_id}>
                <Link to={`/stories/${encodeURIComponent(t.target_id)}`} className={link}>{name}</Link>
                <div>
                  <FollowTargetButton targetType="topic" targetId={t.target_id} name={name} showCount={false} compact following />
                </div>
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}

const SUGGESTED = 5

export function SuggestedTopics({ live, reader }: { live: readonly LiveStory[]; reader: ReaderFollows }) {
  const followed = new Set(reader.follows.filter((f) => f.target_type === 'topic').map((f) => f.target_id))
  const suggested = live.filter((s) => !followed.has(s.id)).slice(0, SUGGESTED)
  if (reader.pending) return null
  return (
    <section className={card} aria-labelledby="feed-suggest-h" data-testid="suggested-topics">
      <h2 id="feed-suggest-h" className={heading}>Suggested topics to follow</h2>
      {suggested.length === 0 ? (
        <p className="mt-1 text-sm text-stone-600">{live.length === 0 ? 'No topics are available right now.' : 'You follow every suggested topic.'}</p>
      ) : (
        <>
          {/* Said before the click (#3578): a new topic follow turns its alerts on. */}
          <p className="mt-1 text-sm text-stone-600">Following a topic also turns on its alerts for places you follow. You can switch them off.</p>
          <ul className="mt-2 list-none space-y-2 p-0">
            {suggested.map((s) => (
              <li key={s.id} className="flex flex-wrap items-center justify-between gap-2">
                <Link to={`/stories/${encodeURIComponent(s.id)}`} className={link}>{s.title}</Link>
                <FollowTargetButton targetType="topic" targetId={s.id} name={s.title} showCount={false} compact following={false} emailSwitch={false} />
              </li>
            ))}
          </ul>
        </>
      )}
      <Link to="/stories" className={link}>All data stories →</Link>
    </section>
  )
}

export function MapsCard() {
  return (
    <section className={card} aria-labelledby="feed-maps-h">
      <h2 id="feed-maps-h" className={heading}>Explore Maps</h2>
      <p className="mt-1 text-sm text-stone-600">See census measures and meeting topics on a map.</p>
      <Link to="/maps" className={link}>Open Maps →</Link>
    </section>
  )
}
