// A row of meeting clips inside Home's feed, after its third card (#5487, #5532). A clip opens /reels at that clip and "See all
// (N)" opens /reels. The Reels tile at the top of Home reads the same request, so the two counts can't differ.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Clapperboard, Play } from 'lucide-react'
import { fetchReels } from '../../api/reels'
import { reelFromClip, voteTally, type Reel } from '../../utils/reels'

/** How many clips the strip shows, and how many it asks for to choose them from. */
export const STRIP_CLIPS = 4
export const STRIP_ASKS = 40

/** The newest clips from different places first: one long meeting can fill the newest page by itself. */
// eslint-disable-next-line react-refresh/only-export-components
export function variedClips(reels: readonly Reel[], n = STRIP_CLIPS): Reel[] {
  const seen = new Set<string>()
  const first = reels.filter((r) => !seen.has(r.place) && Boolean(seen.add(r.place)))
  return [...first, ...reels.filter((r) => !first.includes(r))].slice(0, n)
}

/** The strip isn't filtered by the reader's town, and says so (scope label rule). */
export const STRIP_SCOPE = 'Clips from public meetings · National'

/** "See all (2,325)": the number of clips the API serves, never an estimate; "See all" until it has said. */
// eslint-disable-next-line react-refresh/only-export-components
export function reelsAllLabel(total: number | null): string {
  return total != null && total > 0 ? `See all (${total.toLocaleString('en-US')})` : 'See all'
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
const clipName = (r: Reel) => [r.place, `Clip: AI summary: ${r.headline}`, clipOutcome(r)].filter(Boolean).join(', ')
const frame = 'relative block aspect-[3/4] overflow-hidden rounded-xl bg-[#134e4a]'

function Clip({ reel }: { reel: Reel }) {
  return (
    <li className="min-w-0">
      <Link to={clipHref(reel.id)} className={`${frame} no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700`} aria-label={clipName(reel)}>
        {/* YouTube's still has black bars over and under a wide picture: the scale crops them. */}
        <img src={still(reel.videoId)} alt="" className="h-full w-full scale-[1.34] object-cover" loading="lazy" decoding="async" />
        <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 via-black/75 to-transparent px-2 pb-2 pt-8 text-white">
          <Play size={16} fill="currentColor" aria-hidden="true" />
          {reel.place && <span className="mt-1 line-clamp-2 text-xs font-semibold leading-tight min-[640px]:text-sm">{reel.place}</span>}
        </span>
      </Link>
    </li>
  )
}

/**
 * The drawing. Pure, so it is tested without a request. While the clips load it keeps its room, so the cards under it don't
 * move; once loaded with no clip, or after a failed load, there is no strip.
 */
export function ReelsStripView({ reels, total, pending = false }: { reels: Reel[]; total: number; pending?: boolean }) {
  if (!pending && reels.length === 0) return null
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4" aria-labelledby="feed-reels-h" data-testid="home-reels-strip">
      <div className="flex items-center justify-between gap-2">
        <h3 id="feed-reels-h" className="m-0 flex items-center gap-2 font-display text-lg font-bold text-stone-900"><Clapperboard size={20} aria-hidden="true" />Reels</h3>
        <Link
          to="/reels"
          data-testid="home-reels-all"
          className="inline-flex min-h-[44px] shrink-0 items-center text-sm font-bold text-teal-800 underline underline-offset-4 hover:text-teal-950"
        >
          {reelsAllLabel(pending ? null : total)}
          <span aria-hidden="true">&nbsp;→</span>
        </Link>
      </div>
      <p className="m-0 text-xs font-semibold text-stone-600">{STRIP_SCOPE}</p>
      <ul className="mt-2 grid list-none grid-cols-4 gap-2 p-0 min-[640px]:gap-3">
        {pending
          ? Array.from({ length: STRIP_CLIPS }, (_, i) => <li key={i} className={frame} aria-hidden="true" />)
          : reels.map((r) => <Clip key={r.id} reel={r} />)}
      </ul>
    </section>
  )
}

/** One request for the strip and the Reels tile: they share this key. */
// eslint-disable-next-line react-refresh/only-export-components
export const stripQuery = {
  queryKey: ['reels', 'strip'] as const,
  queryFn: () => fetchReels({ limit: STRIP_ASKS }),
  staleTime: 10 * 60_000,
  retry: 1,
}

/**
 * What both drawings read from the one answer: the clips, and how many the API serves. No answer once the load has ended (it
 * failed) is no clip and a total of 0, so neither is drawn.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function stripState(data: Awaited<ReturnType<typeof fetchReels>> | undefined, isPending: boolean) {
  const reels = (data?.items ?? []).flatMap((c) => reelFromClip(c) ?? [])
  return { reels: variedClips(reels), total: data?.total ?? 0, pending: isPending }
}

export default function ReelsStrip() {
  const { data, isPending } = useQuery(stripQuery)
  return <ReelsStripView {...stripState(data, isPending)} />
}
