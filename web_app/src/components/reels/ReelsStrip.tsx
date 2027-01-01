// A row of meeting clips inside Home's feed, after its third card (#5487, #5532). The clips are from the reader's own places
// when they have any (#5637), and everyone's on Home's National tab, on a state's page and for a reader with none. To a reader
// with a town everyone's clips read "Everywhere", never "National": they have no National tab on /reels. A clip opens /reels
// at that clip and "See all N clips" opens the same list there. The Reels tile on Home reads the same hook, so the two counts
// can't differ.
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQueries, useQuery } from '@tanstack/react-query'
import { Clapperboard, Play } from 'lucide-react'
import { fetchReels, type ReelList } from '../../api/reels'
import { useMyTowns, useOwnTowns } from '../../hooks/useMyTowns'
import { isYoutubePlaceholder } from '../../lib/youtubeThumbnail'
import { formatDateOnly } from '../../lib/dates'
import { addressPlace, feedView } from '../../utils/feed'
import { CLIP_DATE, interleave, myReelSources, placesName, reelPlaces, viralBadgeLabel, voteTally, type Reel, type ReelPlace } from '../../utils/reels'
import { useReaderFollows } from '../feed/useReaderFollows'
import { fileStill } from './clipStill'
import { visibleStripReels } from './missingStill'
import { clipsOf, followQuery } from './useReels'

/** How many clips the strip shows, and how many it asks for to choose them from. */
export const STRIP_CLIPS = 4
export const STRIP_ASKS = 40

/** The newest clip of each place first, or of each meeting: one long meeting can fill the newest page by itself. */
// eslint-disable-next-line react-refresh/only-export-components
export function variedClips(
  reels: readonly Reel[],
  by: (r: Reel) => string = (r) => r.place,
  limit: number = STRIP_CLIPS,
): Reel[] {
  const seen = new Set<string>()
  const first = reels.filter((r) => !seen.has(by(r)) && Boolean(seen.add(by(r))))
  return [...first, ...reels.filter((r) => !first.includes(r))].slice(0, limit)
}

/** For a reader with no town: the strip says it isn't filtered by one (scope label rule). */
export const STRIP_SCOPE = 'Clips from public meetings · National'

/** "See all 2,325 clips": the number of clips the API serves, never an estimate; "See all" until it has said. */
// eslint-disable-next-line react-refresh/only-export-components
export function reelsAllLabel(total: number | null): string {
  return total != null && total > 0 ? (total === 1 ? 'See the clip' : `See all ${total.toLocaleString('en-US')} clips`) : 'See all'
}

/** "Approved 4–1", "Approved", or null when the record has no outcome. */
// eslint-disable-next-line react-refresh/only-export-components
export function clipOutcome(reel: Pick<Reel, 'outcome' | 'voteYes' | 'voteNo'>): string | null {
  if (!reel.outcome) return null
  const tally = voteTally(reel.voteYes, reel.voteNo)
  return tally ? `${reel.outcome} ${tally}` : reel.outcome
}

const still = (reel: Reel) => (reel.player === 'youtube' ? `https://i.ytimg.com/vi/${encodeURIComponent(reel.videoId)}/hqdefault.jpg` : fileStill(reel))
/** What the clip is about, over its picture. A topic clip's headline is its topic already, so it has the body's name. "Viral" has a badge of its own. */
// eslint-disable-next-line react-refresh/only-export-components
export const clipTag = (reel: Pick<Reel, 'kind' | 'bodyName' | 'topics'>): string | null =>
  (reel.kind === 'topic' ? reel.bodyName : reel.topics.find((t) => t.name !== 'Viral')?.name) || null
/** A longer headline is harder to read in capitals. */
const MOST_CAPITALS = 45
const clipHref = (list: string, id: string) => `${list}${list.includes('?') ? '&' : '?'}reel=${encodeURIComponent(id)}`
// A decision clip's headline is our summary and is named as one; topic and viral clips use their own headlines.
const clipName = (r: Reel) => [r.place, r.kind === 'decision' ? `Clip: Summary: ${r.headline}` : `Clip: ${r.headline}`, r.kind === 'viral' ? viralBadgeLabel(r.viralViewCount) : clipOutcome(r)].filter(Boolean).join(', ')
// Two across on a phone, so the words on a clip can be read; four across from there.
const frame = 'relative block aspect-[4/5] min-[640px]:aspect-[3/5] overflow-hidden rounded-xl bg-[#134e4a]'

function Clip({ reel, list, named, onMissing }: { reel: Reel; list: string; named: boolean; onMissing?: () => void }) {
  const outcome = clipOutcome(reel)
  const tag = clipTag(reel)
  const place = named ? reel.place : ''
  const date = reel.date ? formatDateOnly(reel.date, CLIP_DATE) : null
  const src = still(reel)
  return (
    <li className="min-w-0">
      {/* The clip goes with the press, so it plays first even when it isn't in the list's first page. */}
      <Link to={clipHref(list, reel.id)} state={{ opened: reel }} className={`${frame} no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700`} aria-label={clipName(reel)}>
        {/* YouTube's still has black bars over and under a wide picture: the scale crops them. */}
        {src && (
          <img
            src={src}
            alt=""
            className={`h-full w-full object-cover ${reel.player === 'youtube' ? 'scale-[1.34]' : ''}`}
            loading="lazy"
            decoding="async"
            onLoad={(e) => {
              // YouTube's small grey picture means the video is gone; a picture that can't be fetched says nothing about it.
              if (reel.player === 'youtube' && isYoutubePlaceholder(e.currentTarget)) onMissing?.()
            }}
          />
        )}
        {/* The look of the reels we export (#6044, #6055): the topic, the place and the date on teal, the headline in dark boxes. */}
        <span className="absolute inset-x-0 top-0 bg-gradient-to-b from-[#115e59] via-[#115e59]/90 to-transparent px-2.5 pb-8 pt-2.5 text-white">
          <Play size={18} fill="currentColor" aria-hidden="true" className="float-right ml-1.5" />
          {tag && <span className="line-clamp-2 text-xs font-extrabold uppercase leading-tight tracking-wide text-[#99f6e4]" data-testid="strip-clip-tag">{tag}</span>}
          {(place || date) && <span className="mt-0.5 block text-xs font-semibold leading-tight">{place && date ? `${place} · ` : place}{date && <span className="whitespace-nowrap">{date}</span>}</span>}
        </span>
        <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/90 via-black/50 to-transparent px-2.5 pb-3 pt-10 text-white">
          {reel.kind === 'viral'
            ? <span className="mb-1.5 inline-block rounded bg-amber-300 px-1.5 py-0.5 text-xs font-bold leading-tight text-stone-900" data-testid="strip-viral-badge">{viralBadgeLabel(reel.viralViewCount)}</span>
            : outcome && <span className="mb-1.5 inline-block rounded bg-white px-1.5 py-0.5 text-xs font-bold leading-tight text-stone-900">{outcome}</span>}
          <span className="line-clamp-4 text-sm leading-[1.55] min-[640px]:line-clamp-5">
            <span className={`box-decoration-clone bg-[#04181a]/90 px-1.5 py-0.5 font-extrabold ${reel.headline.length <= MOST_CAPITALS ? 'uppercase' : ''}`}>{reel.headline}</span>
          </span>
        </span>
      </Link>
    </li>
  )
}

/**
 * The drawing. Pure, so it is tested without a request. While the clips load it keeps its room, so the cards under it don't
 * move; once loaded with no clip, or after a failed load, there is no strip. Any YouTube clip whose video is gone
 * (YouTube's small grey picture in place of its still, #5785) is quietly dropped and backfilled from ``pool`` when available.
 */
export function ReelsStripView({ reels, pool, total, pending = false, label = STRIP_SCOPE, allTo = '/reels' }: {
  reels: Reel[]
  /** Extra candidate clips to backfill any slot whose YouTube still is missing (#5785). */
  pool?: Reel[]
  total: number | null
  pending?: boolean
  label?: string
  /** The list on /reels these clips are from. */
  allTo?: string
}) {
  const [missingVideos, setMissingVideos] = useState<string[]>([])
  const visible = visibleStripReels(reels, pool, missingVideos, STRIP_CLIPS)
  const markMissing = (videoId: string) =>
    setMissingVideos((ids) => (ids.includes(videoId) ? ids : [...ids, videoId]))

  if (!pending && visible.length === 0) return null
  // One town's clips are named once, in the line under the heading.
  const named = new Set(visible.map((r) => r.place)).size > 1
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4" aria-labelledby="feed-reels-h" data-testid="home-reels-strip">
      <div className="flex items-center justify-between gap-2">
        <h3 id="feed-reels-h" className="m-0 flex items-center gap-2 font-display text-lg font-bold text-stone-900"><Clapperboard size={20} aria-hidden="true" />Reels</h3>
        <div className="flex items-center gap-3">
          {!pending && visible.some((r) => r.kind === 'viral') && (
            <Link
              to="/reels?kinds=viral"
              data-testid="home-reels-viral"
              className="inline-flex min-h-[44px] shrink-0 items-center text-sm font-bold text-stone-700 underline underline-offset-4 hover:text-stone-950"
            >
              Viral clips
            </Link>
          )}
          <Link
            to={allTo}
            data-testid="home-reels-all"
            className="inline-flex min-h-[44px] shrink-0 items-center text-sm font-bold text-teal-800 underline underline-offset-4 hover:text-teal-950"
          >
            {reelsAllLabel(pending ? null : total)}
            <span aria-hidden="true">&nbsp;→</span>
          </Link>
        </div>
      </div>
      {/* While the reader's places are being read the line is held empty, so National never shows first. */}
      <p className="m-0 text-xs font-semibold text-stone-600">{label || '\u00a0'}{!pending && visible.some((r) => r.kind === 'decision') && ' Headlines are AI summaries.'}</p>
      <ul className="mt-2 grid list-none grid-cols-2 gap-2 p-0 min-[640px]:grid-cols-4 min-[640px]:gap-3">
        {pending
          ? Array.from({ length: STRIP_CLIPS }, (_, i) => <li key={i} className={frame} aria-hidden="true" />)
          : visible.map((r) => <Clip key={r.id} reel={r} list={allTo} named={named} onMissing={r.player === 'youtube' ? () => markMissing(r.videoId) : undefined} />)}
      </ul>
    </section>
  )
}

/** National's clips, for the strip and the Reels tile. */
// eslint-disable-next-line react-refresh/only-export-components
export const stripQuery = {
  queryKey: ['reels', 'strip'] as const,
  queryFn: () => fetchReels({ limit: STRIP_ASKS }),
  staleTime: 10 * 60_000,
  retry: 1,
}

/** Curated viral clips surfaced first on the National/Everywhere Home strip (#5959). Separate cache root so ['reels', 'strip'] remains the one shared count query (#5103). */
// eslint-disable-next-line react-refresh/only-export-components
export const viralStripQuery = {
  queryKey: ['reels-viral', 'strip'] as const,
  queryFn: () => fetchReels({ kinds: ['viral'], limit: STRIP_CLIPS }),
  staleTime: 10 * 60_000,
  retry: 1,
}

/** National on Home's National tab, its other national lists and a state's page; otherwise the reader's own places. */
// eslint-disable-next-line react-refresh/only-export-components
export function stripIsNational(params: URLSearchParams): boolean {
  const at = addressPlace(params)
  if (at) return !at.city
  return params.get('scope') === 'national' || !['foryou', 'split'].includes(feedView(params))
}

interface Answer {
  data?: ReelList
  isPending: boolean
  isError?: boolean
}

/**
 * What both drawings read: the clips, how many the list holds, the words that name it and its address on /reels. A total of
 * null is not known (no number is shown); 0 with no clip draws neither, which is what a failed load does: it is never taken
 * as "no clips", so it doesn't bring National in.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function stripState({ places, own, all, viral, waiting = false, hasList = false, hasTown = false, noRecord = null, reading = false }: {
  /** The places asked for, with `own` their answers in the same order. Empty: National. */
  places: readonly ReelPlace[]
  own: readonly Answer[]
  all: Answer
  /** Curated viral clips, prepended on National/Everywhere without altering `total` (#5959). */
  viral?: Answer
  /** The reader's places are still being read. */
  waiting?: boolean
  /** The reader has a list of their own on /reels, so everyone's list has to be named in its address. */
  hasList?: boolean
  /** The reader has a town. */
  hasTown?: boolean
  /** The reader's town when we hold no record of it, so it can't be asked for. */
  noRecord?: string | null
  /** Whether the reader has a town isn't known yet, so everyone's clips aren't named. */
  reading?: boolean
}): { reels: Reel[]; pool?: Reel[]; total: number | null; pending: boolean; label: string; from: string; allTo: string } {
  if (waiting) return { reels: [], total: null, pending: true, label: '', from: '', allTo: '/reels' }
  let empty = false
  if (places.length > 0) {
    const from = placesName(places)
    const mine = { label: `Clips from ${from}.`, from, allTo: '/reels' }
    if (own.some((q) => q.isPending)) return { reels: [], total: null, pending: true, ...mine }
    const ownClips = interleave(own.map((q) => clipsOf(q.data)))
    const pool = variedClips(ownClips, (r) => String(r.meetingId ?? r.videoId), ownClips.length)
    const reels = pool.slice(0, STRIP_CLIPS)
    const failed = own.some((q) => q.isError)
    const total = failed ? null : own.reduce((n, q) => n + (q.data?.total ?? 0), 0)
    if (failed) return { reels, pool, total: reels.length > 0 ? total : 0, pending: false, ...mine }
    if (reels.length > 0) {
      const having = places.filter((_, i) => (own[i]?.data?.total ?? 0) > 0)
      const lacking = places.filter((p) => !having.includes(p))
      const oldest = own.flatMap((q) => q.data?.first_meeting_date ?? []).sort()[0]
      const since = oldest ? ` since ${formatDateOnly(oldest, { month: 'long', year: 'numeric' })}` : ''
      const without = lacking.length > 0 ? ` None yet from ${lacking.length === 1 ? placesName(lacking) : `the other ${lacking.length}`}.` : ''
      return { reels, pool, total, pending: false, label: `Clips from ${placesName(having)}${since}.${without}`, from: placesName(having), allTo: '/reels' }
    }
    empty = true
  }
  const none = empty ? placesName(places) : noRecord
  const viralClips = clipsOf(viral?.data)
  const allClips = clipsOf(all.data)
  const seen = new Set(viralClips.map((r) => r.id))
  const combined = [...viralClips, ...allClips.filter((r) => !seen.has(r.id))]
  const pool = variedClips(combined, (r) => r.place, combined.length)
  return {
    reels: pool.slice(0, STRIP_CLIPS),
    pool,
    total: all.isPending ? null : (all.data?.total ?? 0),
    pending: all.isPending,
    label: none
      ? hasTown ? `No clips from ${none} yet. These are from everywhere.` : `No clips from ${none} yet · National`
      : hasTown ? 'Clips from public meetings · Everywhere' : reading ? '' : STRIP_SCOPE,
    from: 'public meetings',
    allTo: hasList || empty ? '/reels?tab=national' : '/reels',
  }
}

/** The one reading for the strip and the Reels tile, so they can't differ. */
// eslint-disable-next-line react-refresh/only-export-components
export function useReelStrip() {
  const [params] = useSearchParams()
  const reader = useReaderFollows()
  const town = useOwnTowns()
  const { towns } = useMyTowns()
  const hasTown = towns.length > 0
  const hasList = myReelSources(town.towns.map((t) => t.id), reader.follows).length > 0
  const national = stripIsNational(params)
  const stillReading = reader.pending || town.pending
  const waiting = !national && stillReading
  const places = national || waiting ? [] : reelPlaces(town.towns, reader.follows)
  const own = useQueries({ queries: places.map((p) => followQuery({ target_type: 'place', target_id: p.id })) })
  const empty = places.length > 0 && own.every((q) => !q.isPending && !q.isError && clipsOf(q.data).length === 0)
  const all = useQuery({ ...stripQuery, enabled: !waiting && (places.length === 0 || empty) })
  const viral = useQuery({ ...viralStripQuery, enabled: !waiting && (places.length === 0 || empty) })
  const unknown = !national && !waiting && hasTown && !town.failed && town.towns.length === 0 && places.length === 0
  return stripState({
    places,
    own,
    all,
    viral,
    waiting,
    // Before the follows are read, everyone's list is named in the address: it is right with a list of their own and without one.
    hasList: hasList || hasTown || stillReading,
    hasTown,
    noRecord: unknown ? (towns.length > 1 ? `your ${towns.length} towns` : towns[0]!.label) : null,
    reading: stillReading,
  })
}

export default function ReelsStrip() {
  return <ReelsStripView {...useReelStrip()} />
}
