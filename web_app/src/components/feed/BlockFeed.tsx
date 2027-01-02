// "My block" on Home (#5624): what our maps hold around the reader (#5864), then the decisions on record around the neighborhood a signed-in reader saved, newest first.
// Signed out there is no My block (#6101). The saved area is read from the reader's account (`GET /api/me/neighborhood`): it is never in the address, a log or this browser's storage.
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../contexts/AuthContext'
import { useMyNeighborhood, type Neighborhood } from '../../lib/myNeighborhood'
import { TOWNS_HREF } from '../../utils/feed'
import { withinMiles, whereLabel } from '../../utils/nearHome'
import { homeOf, readHome } from '../../utils/savedHome'
import AroundYou from '../block/AroundYou'
import DateBadge from '../DateBadge'
import PanelSkeleton from '../loading/PanelSkeleton'

const NEAR_HOME = '/near-home'
const box = 'm-0 rounded-2xl border border-stone-200 bg-white p-4'
const link = 'inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline'
const button = 'inline-flex min-h-[44px] items-center rounded-full bg-[#0f766e] px-5 font-bold text-white no-underline hover:bg-[#115e59]'

const Heading = ({ children }: { children: ReactNode }) => (
  <h2 id="feed-h" className="m-0 mb-2 font-display text-lg font-bold leading-snug text-stone-900 min-[640px]:text-xl" data-testid="feed-scope">
    {children}
  </h2>
)

/** The drawing, apart from its request, so it is tested without one. */
export function BlockFeedView({ saved, failed, near, nearFailed = false, town, around }: {
  /** The saved area alone. It is quick, so what is around the reader never waits for the decisions (#6054). */
  saved: Neighborhood | undefined
  failed: boolean
  /** The same area with its decisions. Undefined while they load. */
  near: Neighborhood['near'] | undefined
  nearFailed?: boolean
  /** "Testville", or "my towns". */
  town: string
  /** What our maps hold there (#5864), over the decisions. */
  around?: ReactNode
}) {
  const back = <Link to={TOWNS_HREF} className={link}>See decisions in {town}</Link>
  if (failed) {
    return (
      <>
        <Heading>My block</Heading>
        <p role="alert" className={box}>Your neighborhood can’t be loaded right now. {back}</p>
      </>
    )
  }
  if (!saved) return <PanelSkeleton what="your block" minHeight={420} />
  if (!saved.following) {
    return (
      <>
        <Heading>My block</Heading>
        <div className={box} data-testid="block-choose">
          <p className="m-0 text-base font-semibold text-stone-900">See what is decided close to your home.</p>
          <p className="m-0 mb-3 mt-1 text-[15px] text-stone-700">
            Use your location or your ZIP code once. We save only your Census neighborhood, an area of about 600 to 3,000 people, and never your address.
          </p>
          <Link to={NEAR_HOME} className={button}>Choose my neighborhood</Link>
        </div>
      </>
    )
  }
  const pending = near === undefined && !nearFailed
  const unread = !near || near.unavailable?.includes('decision')
  const items = near?.items?.filter((i) => i.kind === 'decision') ?? []
  const total = near?.counts?.decision ?? items.length
  const nearby = `${withinMiles(near?.radius_miles)} of the middle of your neighborhood`
  return (
    <>
      {around && <div className="mb-5">{around}</div>}
      <Heading>Recent decisions · My block</Heading>
      {pending ? (
        <PanelSkeleton what="the decisions near you" minHeight={200} />
      ) : unread ? (
        <p role="alert" className={box}>Decisions near you could not be loaded right now. {back}</p>
      ) : items.length === 0 ? (
        <p className={box} data-testid="block-none">We have no decisions on record {nearby}. {back}</p>
      ) : (
        <>
          <p className="m-0 mb-2 text-sm text-stone-600" data-testid="block-scope">
            {total > items.length ? `The newest ${items.length} of ${total.toLocaleString('en-US')} decisions` : `${total} ${total === 1 ? 'decision' : 'decisions'}`} on record {nearby}.
          </p>
          <ul className="m-0 flex list-none flex-col gap-3 p-0" data-testid="block-cards">
            {items.map((i) => (
              <li key={i.id} className="flex gap-3 rounded-2xl border border-stone-200 bg-white p-4">
                {i.day && <DateBadge date={i.day} />}
                <div className="min-w-0">
                  <Link to={`/decisions/${encodeURIComponent(i.id)}`} state={{ fromHome: true }} className="inline-flex min-h-[44px] items-center font-display text-lg font-bold leading-snug text-stone-900 hover:underline">
                    {i.name}
                  </Link>
                  <p className="m-0 mt-0.5 text-sm text-stone-600">{[i.detail, whereLabel(i, near?.scope)].filter(Boolean).join(' · ')}</p>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="m-0 mt-3 flex flex-wrap gap-x-5 text-[15px]">
        {saved.block_group_geoid && (
          <Link
            to="/reels"
            state={{ nearBlock: { blockGroup: saved.block_group_geoid, place: near?.governing?.jurisdiction_id ?? undefined, placeName: near?.governing?.name ?? undefined, saved: true } }}
            className={link}
          >
            Watch Reels near you
          </Link>
        )}
        <Link to={NEAR_HOME} className={link}>Food, health care and more nearby</Link>
      </p>
    </>
  )
}

export default function BlockFeed({ town }: { town: string }) {
  const { user } = useAuth()
  const { data, isError } = useMyNeighborhood(user?.id, 'none')
  const decisions = useMyNeighborhood(user?.id, 'decision')
  const governing = data?.near?.governing
  // The home kept in this browser for this account, when it is in this neighborhood: then each place has a distance.
  const mine = user ? readHome(String(user.id)) : null
  const home = data?.block_group_geoid && mine?.blocks?.[0]?.geoid.startsWith(data.block_group_geoid) ? homeOf(mine) : null
  const around = data?.block_group_geoid && (
    <AroundYou area={{ block_group: data.block_group_geoid, place: governing?.jurisdiction_id ?? undefined }} town={governing?.name} heading="What is around your block" home={home} />
  )
  return <BlockFeedView saved={data} failed={isError} near={decisions.data ? (decisions.data.near ?? null) : undefined} nearFailed={decisions.isError} town={town} around={around} />
}
