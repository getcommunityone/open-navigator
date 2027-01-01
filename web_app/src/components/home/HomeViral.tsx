// Home's ranked row of viral public meeting moments (#6058), styled with outlined rank numbers tucked beside each
// vertical poster, overlaid title on the lower poster, and a compact view-count tag anchored at the bottom center.
import { useRef, useState, type RefObject } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, Flame, Play } from 'lucide-react'
import { fetchReels } from '../../api/reels'
import { formatDateOnly } from '../../lib/dates'
import { archiveStill } from '../../lib/youtubeThumbnail'
import { CLIP_DATE, formatViralViews, type Reel } from '../../utils/reels'
import { useGoneVideos, withoutGone } from '../reels/missingStill'
import { clipsOf } from '../reels/useReels'
import HowCalculated from '../stance/HowCalculated'

/** The fewest reported views a moment needs to be listed in the Top-10 row. Clips with fewer stay on /reels?kinds=viral. */
export const VIRAL_MIN_VIEWS = 100_000
export const VIRAL_CARDS = 10
export const VIRAL_HREF = '/reels?kinds=viral'

/** Hand-picked YouTube stills where the default thumbnail is a logo or building rather than the room. */
const BETTER_FRAME: Readonly<Record<string, string | undefined>> = {
  MrVXTejK4kI: 'hq3',
  PggYDUr7rPI: 'hq1',
  snj0FscsABA: 'hq2',
}

/** Most viewed first, one clip per meeting, and only clips meeting the verified view threshold. */
// eslint-disable-next-line react-refresh/only-export-components
export function viralMoments(reels: readonly Reel[]): Reel[] {
  const seen = new Set<string>()
  return reels
    .filter((r) => r.kind === 'viral' && (r.viralViewCount ?? 0) >= VIRAL_MIN_VIEWS)
    .sort((a, b) => b.viralViewCount! - a.viralViewCount!)
    .filter((r) => !seen.has(r.videoId) && Boolean(seen.add(r.videoId)))
}

/** Plain disclosure for the ⓘ button: where view counts came from, when checked, and what gets a moment into this row. */
// eslint-disable-next-line react-refresh/only-export-components
export function viralBasis(reels: readonly Reel[]): string {
  const checked = reels.flatMap((r) => r.viralCheckedDate ?? []).sort()[0]
  return [
    `Views are the count reported for the online post that shared each moment${checked ? `, as we read it on ${formatDateOnly(checked, { month: 'long', day: 'numeric', year: 'numeric' })}` : ''}.`,
    'They are not views on CommunityOne.',
    'The numbers go by those views, most first.',
    `A moment is listed here when its post had at least ${VIRAL_MIN_VIEWS.toLocaleString('en-US')} views.`,
    'We chose the moments by hand, so this is not every one.',
    'Pictures are from the same recording, not always the same minute.',
  ].join(' ')
}

/** Candidate stills to try in order: hand-picked YouTube frame or hqdefault, then archive.org thumbnail for file clips. */
// eslint-disable-next-line react-refresh/only-export-components
export function pictures(r: Reel): { src: string; bars: boolean }[] {
  const frame = BETTER_FRAME[r.videoId]
  const yt = r.player === 'youtube' ? `https://i.ytimg.com/vi/${encodeURIComponent(r.videoId)}/${frame ?? 'hqdefault'}.jpg` : frame ? `https://i.ytimg.com/vi/${encodeURIComponent(r.videoId)}/${frame}.jpg` : null
  const archive = archiveStill(r.mediaUrl)
  return [...(yt ? [{ src: yt, bars: true }] : []), ...(archive ? [{ src: archive, bars: false }] : [])]
}

const MANY = 5
const item = 'w-[54vw] max-w-[232px] flex-none snap-start min-[900px]:w-[calc((100%-64px)/5)] min-[900px]:max-w-none'
const poster = 'relative z-10 block aspect-[2/3] flex-1 overflow-hidden rounded-lg bg-[#292524] shadow-md'

function RankNumeral({ rank }: { rank: number }) {
  const wide = rank >= 10
  return (
    <span className="-mr-3.5 z-0 shrink-0 select-none min-[900px]:-mr-4" data-testid="home-viral-rank">
      <span className="sr-only">Number {rank}</span>
      <svg
        aria-hidden="true"
        viewBox={wide ? '0 0 96 104' : '0 0 60 104'}
        className="block h-[78px] w-auto min-[900px]:h-[104px]"
      >
        <text
          x="50%"
          y="94"
          textAnchor="middle"
          fill="#0c0a09"
          stroke="#a8a29e"
          strokeWidth="3"
          paintOrder="stroke fill"
          fontWeight="900"
          fontSize="98"
          fontFamily="system-ui, -apple-system, 'Arial Black', sans-serif"
          letterSpacing={wide ? '-6' : '-2'}
        >
          {rank}
        </text>
      </svg>
    </span>
  )
}

function Card({ reel, rank }: { reel: Reel; rank: number }) {
  const [tried, setTried] = useState(0)
  const pic = pictures(reel)[tried]
  const date = reel.date ? formatDateOnly(reel.date, CLIP_DATE) : null
  const tagText = formatViralViews(reel.viralViewCount) ?? 'Viral'
  const meta = [reel.place, date].filter(Boolean).join(' · ')
  return (
    <li className={item}>
      <Link
        to={`${VIRAL_HREF}&reel=${encodeURIComponent(reel.id)}`}
        state={{ opened: reel }}
        data-testid="home-viral-card"
        className="group block rounded-lg text-white no-underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white"
      >
        <span className="flex items-end">
          <RankNumeral rank={rank} />
          <span className={poster}>
            {pic && (
              <img
                src={pic.src}
                alt=""
                loading="lazy"
                decoding="async"
                onError={() => setTried((n) => n + 1)}
                className={`h-full w-full object-cover ${pic.bars ? 'scale-[1.34]' : ''}`}
              />
            )}
            {/* Smooth bottom dark scrim so the overlaid title stays readable over any frame. */}
            <span
              className="absolute inset-x-0 bottom-0 h-[68%] bg-gradient-to-t from-black/95 via-black/70 to-transparent"
              aria-hidden="true"
            />
            <span
              className="absolute inset-0 hidden place-items-center bg-black/25 opacity-0 transition-opacity [@media(hover:hover)]:grid [@media(hover:hover)]:group-hover:opacity-100"
              aria-hidden="true"
            >
              <span className="grid h-12 w-12 place-items-center rounded-full bg-white text-stone-900 shadow-lg">
                <Play size={22} fill="currentColor" className="ml-0.5" />
              </span>
            </span>
            <span className="absolute inset-x-0 bottom-0 flex flex-col items-center">
              <span className="line-clamp-3 px-2 pb-1.5 text-center text-[13px] font-extrabold leading-tight text-white drop-shadow group-hover:underline min-[900px]:text-[15px]">
                {reel.headline}
              </span>
              <span
                data-testid="home-viral-tag"
                className="inline-block rounded-t bg-[#b91c1c] px-2.5 py-0.5 text-[11px] font-bold leading-tight text-white shadow-sm min-[900px]:text-xs"
              >
                {tagText}
              </span>
            </span>
          </span>
        </span>
        {meta && (
          <span className="mt-1.5 block truncate pl-[34px] text-xs font-medium text-stone-300 min-[900px]:pl-[46px]">
            {meta}
          </span>
        )}
      </Link>
    </li>
  )
}

function Arrows({ list }: { list: RefObject<HTMLOListElement | null> }) {
  const move = (way: 1 | -1) => list.current?.scrollBy({ left: way * list.current.clientWidth, behavior: 'smooth' })
  const button = 'grid h-11 w-11 place-items-center rounded-full border border-white/40 text-white hover:bg-white/15'
  return (
    <span className="hidden gap-2 min-[900px]:flex">
      <button type="button" className={button} aria-label="Earlier viral moments" onClick={() => move(-1)}>
        <ChevronLeft size={22} aria-hidden="true" />
      </button>
      <button type="button" className={button} aria-label="More viral moments" onClick={() => move(1)}>
        <ChevronRight size={22} aria-hidden="true" />
      </button>
    </span>
  )
}

/** Pure presentational view, tested without network requests. Holds space while loading; renders nothing when empty. */
export function HomeViralView({ reels, pending = false }: { reels: readonly Reel[]; pending?: boolean }) {
  const list = useRef<HTMLOListElement>(null)
  const shown = reels.slice(0, VIRAL_CARDS)
  if (!pending && shown.length === 0) return null
  return (
    <section
      aria-labelledby="home-viral-h"
      data-testid="home-viral"
      className="overflow-hidden rounded-2xl bg-[#0c0a09] p-4 text-white [&_.how-calculated-btn]:!text-white [&_.how-calculated-btn]:!opacity-100 min-[900px]:p-6"
    >
      <div className="flex items-center justify-between gap-x-3">
        <div className="flex items-center gap-2">
          <Flame size={24} className="flex-none text-[#fb923c] max-[479px]:hidden" aria-hidden="true" />
          <h2 id="home-viral-h" className="m-0 font-display text-xl font-bold leading-tight text-white min-[900px]:text-2xl">
            Top 10 viral moments in the U.S.
          </h2>
          {shown.length > 0 && <HowCalculated caption={{ basis: viralBasis(shown) }} />}
        </div>
        <div className="flex flex-none items-center gap-5">
          {shown.length > MANY && <Arrows list={list} />}
          <Link
            to={VIRAL_HREF}
            data-testid="home-viral-all"
            className="inline-flex min-h-[44px] flex-none items-center text-[15px] font-bold text-white underline underline-offset-4"
          >
            Watch all<span aria-hidden="true">&nbsp;→</span>
          </Link>
        </div>
      </div>
      <p className="m-0 mt-0.5 text-[15px] text-stone-300">Public meeting clips that spread online, in the official recording.</p>
      <ol
        ref={list}
        className="hide-scroll m-0 -mx-4 mt-3 flex list-none snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-1 pt-0 min-[900px]:mx-0 min-[900px]:scroll-px-0 min-[900px]:gap-4 min-[900px]:px-0"
        aria-label="Viral moments, most viewed first"
      >
        {pending
          ? Array.from({ length: MANY }, (_, i) => (
              <li key={i} className={item} aria-hidden="true">
                <span className="flex items-end">
                  <span className="w-[34px] shrink-0 min-[900px]:w-[46px]" />
                  <span className={poster} />
                </span>
              </li>
            ))
          : shown.map((r, i) => <Card key={r.id} reel={r} rank={i + 1} />)}
      </ol>
    </section>
  )
}

export default function HomeViral() {
  const q = useQuery({
    queryKey: ['reels-viral', 'home'],
    queryFn: () => fetchReels({ kinds: ['viral'], limit: 24 }),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const [gone, setGone] = useState<string[]>([])
  const moments = viralMoments(clipsOf(q.data))
  useGoneVideos(
    moments.filter((r) => r.player === 'youtube').map((r) => r.videoId),
    (id) => setGone((ids) => [...ids, id]),
  )
  return <HomeViralView reels={withoutGone(moments, gone)} pending={q.isPending} />
}
