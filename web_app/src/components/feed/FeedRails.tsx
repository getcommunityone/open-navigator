// The cards beside the feed (#5532), under it on a phone: my towns, the town's weekly email, the topics the reader follows
// and topics to follow. The follow buttons are the site's own (#3569), so a follow here is the same as on a town's page.
import { Link } from 'react-router-dom'
import type { LiveStory } from '../../utils/storyNav'
import { SAVED_PATH } from '../../lib/savedDecisions'
import { myTownsLabel, type MyTown } from '../../utils/myTowns'
import { newsletterTitle } from '../../utils/newsletter'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { townPath } from '../../utils/townPaths'
import { possessive, type HomeTown } from '../home/HomeHero'
import FollowTargetButton from '../FollowTargetButton'
import NewsletterSignup from '../NewsletterSignup'
import { townHref } from '../place/MyTownsRow'
import InlineSkeleton from '../loading/InlineSkeleton'
import type { ReaderFollows } from './useReaderFollows'

const card = 'rounded-2xl border border-stone-200 bg-white p-4'
const heading = 'font-display text-lg font-bold text-stone-900'
const link = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline'

/**
 * The reader's towns, each opening its page, with the active one marked; then any other place they follow (a school
 * district). A followed one has its switch. Nothing is drawn for a reader with no town who follows no place.
 */
export function MyTownsCard({ towns, reader }: { towns: readonly MyTown[]; reader: ReaderFollows }) {
  const places = reader.follows.filter((f) => f.target_type === 'place')
  const others = places.filter((p) => !towns.some((t) => t.id === p.target_id))
  if (towns.length === 0 && others.length === 0) return null
  const switchFor = (id: string | undefined, name: string | null) =>
    id && places.some((p) => p.target_id === id) ? (
      <FollowTargetButton targetType="place" targetId={id} name={name} showCount={false} compact following emailSwitch={false} />
    ) : null
  const row = 'flex flex-wrap items-center justify-between gap-x-2'
  return (
    <section className={card} aria-labelledby="feed-place-h" data-testid="home-my-towns">
      <h2 id="feed-place-h" className={heading}>{towns.length ? myTownsLabel(towns.length) : 'Places you follow'}</h2>
      <ul className="mt-1 list-none space-y-1 p-0">
        {towns.map((t) => (
          <li key={t.label + (t.id ?? '')} className={row}>
            <span className="inline-flex items-center gap-1.5">
              <Link to={townHref(t, townPath)} className={link}>{t.label}</Link>
              {t.active && towns.length > 1 && <span className="text-sm text-stone-600">(active)</span>}
            </span>
            {switchFor(t.id, t.name)}
          </li>
        ))}
        {others.map((p) => (
          <li key={p.target_id} className={row}>
            {p.url ? <Link to={p.url} className={link}>{p.label ?? 'A place you follow'}</Link> : <span>{p.label ?? 'A place you follow'}</span>}
            {switchFor(p.target_id, p.label)}
          </li>
        ))}
      </ul>
      <div className="mt-1 flex flex-wrap gap-x-5 border-t border-stone-200 pt-1">
        <button type="button" className={link} onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}>Change town</button>
        <Link to={SAVED_PATH} className={link}>Saved decisions</Link>
      </div>
    </section>
  )
}

/** The town's weekly email, for a reader whose Home has no picture card to carry it. */
export function WeeklyEmailCard({ town, placeId }: { town: HomeTown; placeId: string | undefined }) {
  if (!placeId) return null
  return (
    <section id="town" className="scroll-mt-[var(--site-header-h,104px)] rounded-2xl border border-[#99f6e4] bg-[#f0fdfa] p-4" aria-labelledby="feed-weekly-h" data-testid="home-weekly">
      <h2 id="feed-weekly-h" className={heading}>{newsletterTitle(town.name)}</h2>
      <p className="mb-3 mt-1 text-sm text-stone-700">Votes and meeting highlights for {town.name}. One email a week, on Mondays.</p>
      <NewsletterSignup key={placeId} jurisdictionId={placeId} placeName={town.name} buttonLabel={`Get ${possessive(town.name)} weekly email`} showEditionLink={false} brief />
    </section>
  )
}

/** For a reader whose Home opens on the feed: what the first screen shows everyone else. */
export function RailLinks() {
  return (
    <nav aria-label="More on this page" className="flex flex-wrap gap-x-5 px-1">
      <a href="#quotes" className={link}>What people say at meetings</a>
      <Link to="/about#impact" className={link}>Our mission</Link>
    </nav>
  )
}

/** The topics the reader follows, each with its switch. A reader who follows none has the topics to follow instead. */
export function FollowedTopics({ reader, titles }: { reader: ReaderFollows; titles: ReadonlyMap<string, string> }) {
  const topics = reader.follows.filter((f) => f.target_type === 'topic')
  if (!reader.failed && !reader.pending && topics.length === 0) return null
  return (
    <section className={card} aria-labelledby="feed-topics-h" data-testid="followed-topics">
      <h2 id="feed-topics-h" className={heading}>Topics you follow</h2>
      {reader.failed ? (
        <p role="alert" className="mt-1 text-sm text-red-700">Your follows could not be loaded right now.</p>
      ) : reader.pending ? (
        <p className="mt-1"><InlineSkeleton width="18ch" /></p>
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
          <p className="mt-1 text-sm text-stone-600">Following a topic also turns on its alerts for places you follow. You can switch them off.{reader.signedIn ? '' : ' You’ll be asked to sign in.'}</p>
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
