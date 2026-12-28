// Home's meeting clips (#5487): one row under the band below 1200 px, and a card in the right column from 1200 px.
// Both read the same request, so Home asks for the clips once. A clip opens /reels at that clip; "See all (N)" opens /reels.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchReels } from '../../api/reels'
import { reelFromClip, voteTally, type Reel } from '../../utils/reels'

/** How many clips the row asks for. The column shows the first three of them. */
export const STRIP_CLIPS = 8
const COLUMN_CLIPS = 3

/** The strip isn't filtered by the reader's town, and says so (scope label rule). */
export const STRIP_SCOPE = 'Clips from local meetings · National'

/** "See all (2,325)": the number of clips the API serves, never an estimate. */
// eslint-disable-next-line react-refresh/only-export-components
export function reelsAllLabel(total: number): string {
  return `See all (${total.toLocaleString('en-US')})`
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

function RowClip({ reel }: { reel: Reel }) {
  const outcome = clipOutcome(reel)
  return (
    <li className="w-[144px] shrink-0 snap-start">
      <Link to={clipHref(reel.id)} aria-label={clipName(reel)} className="relative block h-[180px] overflow-hidden rounded-xl bg-stone-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700">
        <img src={still(reel.videoId)} alt="" loading="lazy" className="h-full w-full object-cover" />
        {outcome && (
          <span className="absolute left-1.5 top-1.5 max-w-[130px] overflow-hidden text-ellipsis whitespace-nowrap rounded-full bg-white px-2 py-0.5 text-[11px] font-bold text-stone-900">
            {outcome}
          </span>
        )}
        <span className="absolute inset-x-0 bottom-0 block bg-gradient-to-t from-black via-black/85 to-transparent px-2 pb-2 pt-8 text-white">
          {reel.place && <span className="block text-[11px] font-bold uppercase tracking-wide text-teal-200">{reel.place}</span>}
          <span className="line-clamp-2 text-[13px] font-semibold leading-snug">{reel.headline}</span>
        </span>
      </Link>
    </li>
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

const ROW_BOX = 'mx-auto max-w-[1240px] px-4 pt-4 min-[900px]:px-6 min-[1200px]:hidden'

/**
 * The strip's two drawings. Pure, so it is tested without a request. While the clips load, the row holds its room so the
 * feed under it doesn't jump; once loaded with no clip (or a failed load) nothing is drawn.
 */
export function ReelsStripView({ layout, reels, total, pending = false }: { layout: 'row' | 'column'; reels: Reel[]; total: number; pending?: boolean }) {
  if (pending && layout === 'row') {
    return (
      <div className={ROW_BOX} aria-hidden="true" data-testid="home-reels-wait">
        <div className="h-[304px] rounded-2xl border border-stone-200 bg-white" />
      </div>
    )
  }
  if (reels.length === 0) return null
  if (layout === 'column') {
    return (
      <section className="hidden rounded-2xl border border-stone-200 bg-white p-4 min-[1200px]:block" aria-labelledby="feed-reels-h" data-testid="home-reels-column">
        <div className="flex items-center justify-between gap-2">
          <h2 id="feed-reels-h" className="font-display text-lg font-bold text-stone-900">Reels</h2>
          <AllLink total={total} />
        </div>
        <p className="m-0 text-xs font-semibold text-stone-600">{STRIP_SCOPE}</p>
        <ul className="mt-2 grid list-none grid-cols-3 gap-2 p-0">
          {reels.slice(0, COLUMN_CLIPS).map((r) => <ColumnClip key={r.id} reel={r} />)}
        </ul>
      </section>
    )
  }
  return (
    <section className={ROW_BOX} aria-labelledby="home-reels-h" data-testid="home-reels-row">
      <div className="rounded-2xl border border-stone-200 bg-white p-4">
        <div className="flex items-end justify-between gap-3">
          <div className="min-w-0">
            <p className="m-0 text-xs font-semibold text-stone-600">{STRIP_SCOPE}</p>
            <h2 id="home-reels-h" className="font-display text-xl font-bold text-stone-900">Watch Reels</h2>
          </div>
          <AllLink total={total} />
        </div>
        {/* The padding keeps a clip's focus ring inside the scrolling box, which would cut it off. */}
        <ul className="-mx-1 mt-1 flex list-none snap-x snap-proximity scroll-px-1 gap-3 overflow-x-auto overscroll-x-contain p-1 pb-2 [scrollbar-width:thin]" aria-label="Meeting clips">
          {reels.map((r) => <RowClip key={r.id} reel={r} />)}
        </ul>
        <p className="m-0 mt-1 text-xs text-stone-600">Headlines are AI summaries of the meeting record.</p>
      </div>
    </section>
  )
}

/** One request for both drawings: they share this key. */
// eslint-disable-next-line react-refresh/only-export-components
export const stripQuery = {
  queryKey: ['reels', 'strip'] as const,
  queryFn: () => fetchReels({ limit: STRIP_CLIPS }),
  staleTime: 10 * 60_000,
  retry: 1,
}

export default function ReelsStrip({ layout }: { layout: 'row' | 'column' }) {
  const { data, isPending } = useQuery(stripQuery)
  const reels = (data?.items ?? []).flatMap((c) => reelFromClip(c) ?? [])
  return <ReelsStripView layout={layout} reels={reels} total={data?.total ?? 0} pending={isPending} />
}
