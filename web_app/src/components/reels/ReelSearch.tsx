// "Search reels" (#5589), in the card's place: the clips whose served words match, newest meeting first, and "Play all" to make
// them the list. Before a word is typed it lists the main feed. A result opens at its own number in the list. A reader with a
// town has "Clips from everywhere" at the top: their one way to that list (#5637).
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import { fetchReelsOverview } from '../../api/reelMap'
import { choiceKey, clipCount, SEARCH_MAX, SEARCH_MIN, type ReelChoice } from '../../utils/reelChoice'
import { reelFromClip, type Reel } from '../../utils/reels'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { busyProps } from '../loading/words'
import { DARK_LOADING } from './map/mapColors'
import MomentRow from './map/MomentRow'
import PlayAll from './PlayAll'
import { choiceFeed } from './useReels'

/** A pause in typing this long asks the API. */
const PAUSE_MS = 300
const more = 'mt-3 min-h-[44px] w-full rounded-full border border-teal-300 px-4 text-[15px] font-bold text-teal-200 hover:bg-[#16211f]'

/** Where a search with no clip goes on: the site's own search, with the same words. */
// eslint-disable-next-line react-refresh/only-export-components
export const siteSearchHref = (words: string): string => `/search?${new URLSearchParams({ q: words })}`

export function NoClips({ words }: { words: string }) {
  return (
    <>
      <p className="text-[15px] text-stone-200">No clips for “{words}”.</p>
      <Link to={siteSearchHref(words)} className="mt-3 inline-flex min-h-[44px] items-center text-[15px] font-bold text-teal-200 underline underline-offset-4">Search the whole site</Link>
    </>
  )
}

/** Opens everyone's clips. Its count is the main feed's, when the panel already has it: it asks for nothing itself. */
function Everywhere({ onPress }: { onPress: () => void }) {
  const total = useInfiniteQuery({ ...choiceFeed(null), enabled: false }).data?.pages[0]?.total
  return (
    <button type="button" onClick={onPress} data-testid="reels-everywhere" className="mb-2 flex min-h-[44px] w-full items-center justify-between gap-3 rounded-xl border border-teal-300 px-4 py-2 text-left text-[15px] font-bold text-teal-200 hover:bg-[#16211f]">
      <span>Clips from everywhere</span>
      {total ? <span className="font-semibold text-stone-200">{clipCount(total)}</span> : null}
    </button>
  )
}

/** Topics with their clip counts, to play one (#5698): all of them with nothing typed, else those whose name has the words. */
function Topics({ words, onPress }: { words: string; onPress: (slug: string) => void }) {
  const { data } = useQuery({ queryKey: ['reels', 'overview'], queryFn: fetchReelsOverview, staleTime: 10 * 60_000, retry: 1 })
  const found = (data?.topics ?? []).filter((t) => t.name.toLowerCase().includes(words.toLowerCase()))
  if (found.length === 0) return null
  return (
    <ul aria-label="Topics" className="m-0 mb-2 flex list-none gap-2 overflow-x-auto p-0 pb-1 [scrollbar-width:thin]">
      {found.map((t) => (
        <li key={t.slug} className="shrink-0">
          <button type="button" onClick={() => onPress(t.slug)} data-testid="reels-topic" className="min-h-[44px] whitespace-nowrap rounded-full bg-[#1d2b29] px-4 text-[15px] font-bold text-teal-200 hover:bg-[#29403c]">
            {t.name} <span className="font-semibold text-stone-200">{clipCount(t.moments)}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}

/** What was found for one choice, or with none the main feed. `counted`: the main feed's number is already on the panel. */
function Results({ choice, currentId, onPlay, counted = false }: { choice: ReelChoice | null; currentId: string; onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void; counted?: boolean }) {
  const q = useInfiniteQuery(choiceFeed(choice))
  if (q.isPending) return <PanelSkeleton className={DARK_LOADING} what="the clips" minHeight={240} />
  if (!q.data) return <LoadError className="!text-stone-200" what="the clips" onRetry={() => void q.refetch()} />
  const total = q.data.pages[0]?.total ?? 0
  if (total === 0) return choice ? <div role="status"><NoClips words={choice.value} /></div> : <p className="text-[15px] text-stone-200">No clips to show yet.</p>
  // As Reels counts them, so a result opens at its own number.
  const clips = q.data.pages.flatMap((p) => p.items).filter((c) => reelFromClip(c))
  return (
    <>
      {!(counted && !choice) && (
        <div className="mb-2 flex min-h-[44px] items-center justify-between gap-3">
          <p role="status" className="text-[15px] font-semibold text-stone-200">{choice ? clipCount(total) : `All ${clipCount(total)}`}</p>
          {choice && <PlayAll count={total} of={`clips for ${choice.value}`} onPress={() => onPlay(choice)} />}
        </div>
      )}
      <ul aria-label="Clips found" className="m-0 flex list-none flex-col gap-2 p-0">
        {clips.map((c, i) => (
          <MomentRow key={c.reel_id} clip={c} currentId={currentId} onPlay={(reel) => onPlay(choice, i, reel)} search={choice?.value} note={null} showPlace still />
        ))}
      </ul>
      {q.isFetchNextPageError && <p role="status" className="mt-3 text-sm text-stone-200">The next clips could not be loaded. Please try again.</p>}
      {q.hasNextPage && <button type="button" onClick={() => void q.fetchNextPage()} {...busyProps(q.isFetchingNextPage, more)}>Show more</button>}
    </>
  )
}

export default function ReelSearch({ start = '', currentId, onPlay, onClose, everywhere = false }: {
  /** The words already searched, when the reader comes back to change them. */
  start?: string
  /** The clip the reader was on. */
  currentId: string
  /** A result, or "Play all" with no result. A null choice is the main feed. */
  onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void
  onClose: () => void
  /** A reader with a town: the panel offers everyone's clips. */
  everywhere?: boolean
}) {
  const [typed, setTyped] = useState(start)
  const [asked, setAsked] = useState(start.trim())
  const field = useRef<HTMLInputElement>(null)
  useEffect(() => {
    field.current?.focus()
  }, [])
  useEffect(() => {
    const timer = setTimeout(() => setAsked(typed.trim()), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [typed])
  const choice: ReelChoice | null = asked.length >= SEARCH_MIN ? { kind: 'q', value: asked } : null
  return (
    <section
      aria-label="Search reels"
      className="flex min-h-0 flex-1 flex-col text-white"
      data-testid="reel-search"
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
      }}
    >
      <form
        role="search"
        className="flex shrink-0 items-center gap-1 px-3 py-1.5"
        onSubmit={(e) => {
          e.preventDefault()
          setAsked(typed.trim())
          // A phone's keyboard goes, so the results have the screen.
          field.current?.blur()
        }}
      >
        <span className="relative min-w-0 flex-1">
          <Search size={18} aria-hidden="true" className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-stone-300" />
          <input
            ref={field}
            type="search"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            maxLength={SEARCH_MAX}
            aria-label="Search reels"
            placeholder="Town, topic or decision"
            autoComplete="off"
            enterKeyHint="search"
            className="h-11 w-full rounded-full border border-stone-400 bg-[#292524] pl-10 pr-3 text-base text-white [color-scheme:dark] placeholder:text-stone-300 focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-teal-300"
          />
        </span>
        <button type="button" onClick={onClose} className="min-h-[44px] shrink-0 rounded-lg px-3 text-[15px] font-bold hover:bg-[#292524]">Close</button>
      </form>
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 pb-4 pt-1" tabIndex={-1}>
        {everywhere && <Everywhere onPress={() => onPlay(null)} />}
        <Topics words={typed.trim()} onPress={(slug) => onPlay({ kind: 'topic', value: slug })} />
        <Results key={choice ? choiceKey(choice) : 'all'} choice={choice} currentId={currentId} onPlay={onPlay} counted={everywhere} />
      </div>
    </section>
  )
}
