// Home's meeting clips: a card in the right column from 1200 px (#5487), and one "Watch Reels (N)" link in the heading
// of the quotes row at every width (#5498). The link replaced the row of clips a phone had under the band, so the feed
// starts sooner. Both read the same request, so Home asks for the clips once and the two counts can't differ.
// A clip opens /reels at that clip; the link and "See all (N)" open /reels.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchReels } from '../../api/reels'
import { reelFromClip, voteTally, type Reel } from '../../utils/reels'

/** How many clips the card asks for and shows. */
export const STRIP_CLIPS = 3

/** The strip isn't filtered by the reader's town, and says so (scope label rule). */
export const STRIP_SCOPE = 'Clips from local meetings · National'

/** "See all (2,325)": the number of clips the API serves, never an estimate. */
// eslint-disable-next-line react-refresh/only-export-components
export function reelsAllLabel(total: number): string {
  return `See all (${total.toLocaleString('en-US')})`
}

/** "Watch Reels (2,325)": the same number as the card's. No number until the API has given one. */
// eslint-disable-next-line react-refresh/only-export-components
export function reelsWatchLabel(total: number | null): string {
  return total != null && total > 0 ? `Watch Reels (${total.toLocaleString('en-US')})` : 'Watch Reels'
}

/** "Approved 4–1", "Approved", or null when the record has no outcome. */
// eslint-disable-next-line react-refresh/only-export-components
export function clipOutcome(reel: Pick<Reel, 'outcome' | 'voteYes' | 'voteNo'>): string | null {
  if (!reel.outcome) return null
  const tally = voteTally(reel.voteYes, reel.voteNo)
  return tally ? `${reel.outcome} ${tally}` : reel.outcome
}

const still = (videoId: string) => `https://i.ytimg.com/vi/${encodeURIComponent(videoId)}/hqdefault.jpg`
const clipHref = (id: string) => `/reels?reel=${encodeURIComponent(id)}`
const clipName = (r: Reel) => [`Clip: AI summary: ${r.headline}`, clipOutcome(r), r.place].filter(Boolean).join(', ')

function AllLink({ total }: { total: number }) {
  return (
    <Link
      to="/reels"
      data-testid="home-reels-all"
      className="inline-flex min-h-[44px] shrink-0 items-center text-sm font-bold text-teal-800 underline underline-offset-4 hover:text-teal-950"
    >
      {reelsAllLabel(total)}
      <span aria-hidden="true">&nbsp;→</span>
    </Link>
  )
}

function ColumnClip({ reel }: { reel: Reel }) {
  return (
    <li>
      <Link to={clipHref(reel.id)} className="relative block overflow-hidden rounded-lg bg-stone-900" style={{ aspectRatio: '9 / 16' }} aria-label={clipName(reel)}>
        <img src={still(reel.videoId)} alt="" className="h-full w-full object-cover" loading="lazy" />
        {reel.place && <span className="absolute inset-x-0 bottom-0 bg-black/70 px-1 py-0.5 text-[11px] font-semibold text-white">{reel.place}</span>}
      </Link>
    </li>
  )
}

/**
 * The card's drawing. Pure, so it is tested without a request. Nothing is drawn while the clips load (the column has
 * other cards, so nothing jumps), or once loaded with no clip, or after a failed load.
 */
export function ReelsStripView({ reels, total }: { reels: Reel[]; total: number }) {
  if (reels.length === 0) return null
  return (
    <section className="hidden rounded-2xl border border-stone-200 bg-white p-4 min-[1200px]:block" aria-labelledby="feed-reels-h" data-testid="home-reels-column">
      <div className="flex items-center justify-between gap-2">
        <h2 id="feed-reels-h" className="font-display text-lg font-bold text-stone-900">Reels</h2>
        <AllLink total={total} />
      </div>
      <p className="m-0 text-xs font-semibold text-stone-600">{STRIP_SCOPE}</p>
      <ul className="mt-2 grid list-none grid-cols-3 gap-2 p-0">
        {reels.slice(0, STRIP_CLIPS).map((r) => <ColumnClip key={r.id} reel={r} />)}
      </ul>
    </section>
  )
}

/**
 * The link to Reels in the heading of Home's quotes row (#5498). Pure. While the count loads the link is drawn without
 * a number, so the heading keeps its height; once loaded with no clip (or a failed load) there is no link.
 */
export function WatchReelsLinkView({ total, pending = false }: { total: number; pending?: boolean }) {
  if (!pending && total <= 0) return null
  return (
    <Link
      to="/reels"
      data-testid="home-reels-watch"
      className="inline-flex min-h-[44px] shrink-0 items-center text-sm font-bold text-teal-800 underline underline-offset-4 hover:text-teal-950 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
    >
      {reelsWatchLabel(pending ? null : total)}
      <span aria-hidden="true">&nbsp;→</span>
    </Link>
  )
}

/** One request for the card and the link: they share this key. */
// eslint-disable-next-line react-refresh/only-export-components
export const stripQuery = {
  queryKey: ['reels', 'strip'] as const,
  queryFn: () => fetchReels({ limit: STRIP_CLIPS }),
  staleTime: 10 * 60_000,
  retry: 1,
}

/**
 * What both drawings read from the one answer: the clips for the card, and the number of clips the API serves for both.
 * No answer once the load has ended (it failed) is no clip and a total of 0, so neither is drawn.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function stripState(data: Awaited<ReturnType<typeof fetchReels>> | undefined, isPending: boolean) {
  const reels = (data?.items ?? []).flatMap((c) => reelFromClip(c) ?? [])
  return { reels, total: data?.total ?? 0, pending: isPending }
}

function useStrip() {
  const { data, isPending } = useQuery(stripQuery)
  return stripState(data, isPending)
}

export function WatchReelsLink() {
  const { total, pending } = useStrip()
  return <WatchReelsLinkView total={total} pending={pending} />
}

export default function ReelsStrip() {
  const { reels, total } = useStrip()
  return <ReelsStripView reels={reels} total={total} />
}
