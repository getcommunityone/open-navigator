// The cards beside the feed (#5532, #5566), under it on a phone: my towns, the ways into the rest of the site, the topics the
// reader follows and topics to follow. The follow buttons are the site's own (#3569), so a follow here is the same as on a
// town's page. The next meetings and the weekly email are cards of their own (NextMeetings, WeeklyBox).
import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Bookmark, Clapperboard, Landmark, Map as MapIcon, MessageSquareQuote, Users } from 'lucide-react'
import { useLocation as useSavedTown } from '../../contexts/LocationContext'
import type { LiveStory } from '../../utils/storyNav'
import { SAVED_PATH } from '../../lib/savedDecisions'
import { myTownsLabel, type MyTown } from '../../utils/myTowns'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { PLAIN_NAMES } from '../../utils/plainNames'
import { townPath } from '../../utils/townPaths'
import { DATA_EXPLORER_ENTRY } from '../../utils/dataExplorerPaths'
import FollowTargetButton from '../FollowTargetButton'
import MoneyGameModal from '../MoneyGameModal'
import { townHref } from '../place/MyTownsRow'
import { SAY_PATH } from '../say/sayWords'
import InlineSkeleton from '../loading/InlineSkeleton'
import type { ReaderFollows } from './useReaderFollows'

const card = 'rounded-2xl border border-stone-200 bg-white p-4'

/** One card for everything a reader follows (owner, 2026-12-29, #5628): the towns, their topics, then topics to follow. */
export function FollowCard({ children }: { children: ReactNode }) {
  return <div className={`${card} divide-y divide-stone-200 [&>section]:py-4 [&>section:first-child]:pt-0 [&>section:last-child]:pb-0`} data-testid="follow-card">{children}</div>
}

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
      <FollowTargetButton targetType="place" targetId={id} name={name} showCount={false} following emailSwitch={false} />
    ) : null
  const row = 'flex flex-wrap items-center justify-between gap-x-2'
  return (
    <section aria-labelledby="feed-place-h" data-testid="home-my-towns">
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
      <button type="button" className={link} onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}>Change town</button>
    </section>
  )
}

const shortcut = 'flex min-h-[44px] w-full items-center gap-2.5 rounded-lg border-0 bg-transparent px-2 text-left text-[15px] font-semibold text-stone-900 no-underline hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal-700'

/** The rest of the site a reader comes to Home for (#5566), each on its own line. `townId`: the reader's town, for its officials. */
export function Shortcuts({ townId }: { townId?: string }) {
  const { location } = useSavedTown()
  const [taxes, setTaxes] = useState(false)
  const line = (icon: ReactNode, words: string) => (
    <>
      <span className="flex-none text-[#0f766e]" aria-hidden="true">{icon}</span>
      {words}
    </>
  )
  return (
    <section className={card} aria-labelledby="feed-shortcuts-h" data-testid="home-shortcuts">
      <h2 id="feed-shortcuts-h" className={heading}>Explore</h2>
      <ul className="m-0 mt-1 list-none p-0">
        <li><Link to={SAY_PATH} className={shortcut}>{line(<MessageSquareQuote size={18} />, 'What people say')}</Link></li>
        <li><Link to="/reels" className={shortcut}>{line(<Clapperboard size={18} />, 'Reels')}</Link></li>
        <li><button type="button" className={shortcut} onClick={() => setTaxes(true)}>{line(<Landmark size={18} />, PLAIN_NAMES.taxes)}</button></li>
        <li><Link to={DATA_EXPLORER_ENTRY} className={shortcut}>{line(<MapIcon size={18} />, 'Maps')}</Link></li>
        <li><Link to={townId ? townPath(townId, 'government') : '/people'} className={shortcut}>{line(<Users size={18} />, 'Officials and their votes')}</Link></li>
        <li><Link to={SAVED_PATH} className={shortcut}>{line(<Bookmark size={18} />, 'Saved decisions')}</Link></li>
      </ul>
      {/* The real calculator, which asks for a place when none is known. */}
      <MoneyGameModal
        open={taxes}
        onClose={() => setTaxes(false)}
        stateCode={location?.state}
        city={location?.city || undefined}
        county={location?.county || undefined}
        requestedLabel={location?.city || location?.county || location?.state || undefined}
        initialStage="estimate"
      />
    </section>
  )
}

/** The topics the reader follows, each with its switch. A reader who follows none has the topics to follow instead. */
export function FollowedTopics({ reader, titles }: { reader: ReaderFollows; titles: ReadonlyMap<string, string> }) {
  const topics = reader.follows.filter((f) => f.target_type === 'topic')
  if (!reader.failed && !reader.pending && topics.length === 0) return null
  return (
    <section aria-labelledby="feed-topics-h" data-testid="followed-topics">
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
                  <FollowTargetButton targetType="topic" targetId={t.target_id} name={name} showCount={false} following />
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
    <section aria-labelledby="feed-suggest-h" data-testid="suggested-topics">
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
                <FollowTargetButton targetType="topic" targetId={s.id} name={s.title} showCount={false} following={false} emailSwitch={false} quiet />
              </li>
            ))}
          </ul>
        </>
      )}
      <Link to="/stories" className={link}>All data stories →</Link>
    </section>
  )
}
