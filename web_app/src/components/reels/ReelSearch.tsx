// "Search reels" (#5589, #5834): from 1,024 px uses the full page width with topics in a scrollable left list and clip
// picture cards in a grid beside it; on a phone uses one vertical scroll with wrapped topics (no hidden sideways row).
// Pressing a topic filters in place and pressing it again clears it. Before a word is typed, a reader with a town sees
// their own towns' clips first, named, with "Clips from everywhere" one press away (#5637, #5834).
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useInfiniteQuery, useQueries } from '@tanstack/react-query'
import { Play, Search } from 'lucide-react'
import type { ReelClip } from '../../api/reels'
import { formatDateOnly } from '../../lib/dates'
import { excerptAroundMark, highlightSnippet } from '../../lib/highlight'
import { INITIAL_THUMBNAIL_STATE, isYoutubePlaceholder, onThumbnailError } from '../../lib/youtubeThumbnail'
import { choiceKey, clipCount, markWords, SEARCH_MAX, type ReelChoice } from '../../utils/reelChoice'
import { CLIP_DATE, interleave, placesName, reelFromClip, topicSaid, type Reel, type ReelPlace } from '../../utils/reels'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { busyProps } from '../loading/words'
import { DARK_LOADING } from './map/mapColors'
import { useReelsOverview } from './map/useReelsOverview'
import PlayAll from './PlayAll'
import { activeSearchChoice, toggleSearchTopic } from './reelSearchHelpers'
import { choiceFeed, clipsOf, followQuery } from './useReels'

/** A pause in typing this long asks the API. */
const PAUSE_MS = 300
const more = 'mt-4 min-h-[44px] w-full rounded-full border border-teal-300 px-4 text-[15px] font-bold text-teal-200 hover:bg-[#16211f]'
const DARK_SCROLL = '[color-scheme:dark] [scrollbar-color:#44403c_#0c0a09] [scrollbar-width:thin]'
const MOBILE_TOPICS_COLLAPSED = 12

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
    <button type="button" onClick={onPress} data-testid="reels-everywhere" className="mb-3 flex min-h-[44px] w-full items-center justify-between gap-3 rounded-xl border border-teal-300 px-4 py-2 text-left text-[15px] font-bold text-teal-200 hover:bg-[#16211f]">
      <span>Clips from everywhere</span>
      {total ? <span className="font-semibold text-stone-200">{clipCount(total)}</span> : null}
    </button>
  )
}

/**
 * Topics with their clip counts (#5698, #5834): on desktop (>= 1024 px) a full vertical list in the left column;
 * on a phone a wrapped set of chips (no hidden sideways scroll), expandable when long. Pressing a topic filters
 * the clips in place; pressing it again clears it.
 */
function Topics({ words, selected, onPress }: { words: string; selected: string | null; onPress: (slug: string) => void }) {
  const { data } = useReelsOverview(null, undefined)
  const [expanded, setExpanded] = useState(false)
  const found = (data?.topics ?? []).filter((t) => t.name.toLowerCase().includes(words.toLowerCase()))
  if (found.length === 0) return null
  const showToggle = !words && found.length > MOBILE_TOPICS_COLLAPSED
  return (
    <div className="mb-3 lg:mb-0">
      <h2 className="mb-2 mt-0 text-xs font-bold uppercase tracking-wider text-stone-400">Topics</h2>
      <ul aria-label="Topics" className="m-0 flex list-none flex-wrap gap-2 p-0 lg:flex-col lg:flex-nowrap lg:gap-1">
        {found.map((t, idx) => {
          const active = selected === t.slug
          const hideOnPhone = showToggle && !expanded && idx >= MOBILE_TOPICS_COLLAPSED && !active
          return (
            <li key={t.slug} className={hideOnPhone ? 'hidden lg:block' : undefined}>
              <button
                type="button"
                onClick={() => onPress(t.slug)}
                aria-pressed={active}
                data-testid="reels-topic"
                className={`flex min-h-[44px] items-center justify-between gap-2 rounded-full px-3.5 py-1.5 text-left text-[14px] font-bold transition-colors lg:w-full lg:rounded-lg lg:px-3 ${
                  active
                    ? 'border border-teal-300 bg-[#0f766e] text-white'
                    : 'bg-[#1d2b29] text-teal-200 hover:bg-[#29403c]'
                }`}
              >
                <span className="min-w-0 truncate">{t.name}</span>
                <span className={`shrink-0 text-xs font-semibold ${active ? 'text-teal-100' : 'text-stone-300'}`}>{clipCount(t.moments)}</span>
              </button>
            </li>
          )
        })}
      </ul>
      {showToggle && (
        <button
          type="button"
          onClick={() => setExpanded((v) => !v)}
          data-testid="reels-topics-toggle"
          className="mt-2 min-h-[44px] text-sm font-bold text-teal-300 underline underline-offset-4 lg:hidden"
        >
          {expanded ? 'Show fewer topics' : `Show all ${found.length} topics`}
        </button>
      )}
    </div>
  )
}

/** Picture card for a clip in Reels search (#5834): no unlabeled raw start timestamp. */
function SearchClipCard({ clip, currentId, onPlay, search }: {
  clip: ReelClip & { theme?: string | null }
  currentId: string
  onPlay: (reel: Reel) => void
  search?: string
}) {
  const [picture, setPicture] = useState(INITIAL_THUMBNAIL_STATE)
  const reel = reelFromClip(clip)
  if (!reel) return null
  const current = reel.id === currentId
  const said = reel.kind === 'topic' ? topicSaid(reel) : null
  const where = [reel.place, formatDateOnly(reel.date, CLIP_DATE), search && reel.bodyName].filter(Boolean).join(' · ')
  const mark = (text: string) => (search ? highlightSnippet(markWords(text, search)) : text)
  const matched = clip.matched_text
  const sentence = matched && matched.split(/<\/?mark>/).join('') !== reel.headline ? matched : null
  return (
    <li className="min-w-0">
      <button
        type="button"
        onClick={() => onPlay(reel)}
        aria-current={current ? 'true' : undefined}
        data-testid="search-clip-card"
        className={`flex h-full w-full flex-col overflow-hidden rounded-xl border text-left transition-colors ${
          current ? 'border-amber-300 bg-[#2b2413]' : 'border-[#2c3a38] bg-[#16211f] hover:bg-[#1d2b29]'
        }`}
      >
        <span className="relative block aspect-video w-full shrink-0 overflow-hidden bg-stone-900" aria-hidden="true">
          {reel.player === 'youtube' && picture.idx === 0 && (
            <img
              src={`https://i.ytimg.com/vi/${encodeURIComponent(reel.videoId)}/mqdefault.jpg`}
              alt=""
              loading="lazy"
              className="h-full w-full object-cover"
              onError={() => setPicture(onThumbnailError)}
              onLoad={(e) => {
                if (isYoutubePlaceholder(e.currentTarget)) setPicture(onThumbnailError)
              }}
            />
          )}
          <span className="absolute inset-0 grid place-items-center bg-black/25">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-black/60">
              <Play size={18} fill="white" className="translate-x-0.5 text-white" />
            </span>
          </span>
        </span>
        <span className="flex min-w-0 flex-1 flex-col gap-1 p-3">
          <span className="line-clamp-2 text-[15px] font-semibold leading-snug text-white">{mark(reel.headline)}</span>
          {said && <span className="line-clamp-2 text-xs leading-snug text-stone-200">{said}</span>}
          {sentence && <span className="line-clamp-2 text-xs leading-snug text-stone-200">{highlightSnippet(excerptAroundMark(sentence, 130))}</span>}
          {where && <span className="mt-auto pt-1 text-xs leading-snug text-stone-300">{mark(where)}</span>}
          {current && <span className="text-xs font-semibold text-amber-300">The clip you were on</span>}
        </span>
      </button>
    </li>
  )
}

/** Reader's own towns' clips when nothing is typed or filtered (#5834). Falls back to everywhere if empty. */
function OwnTownResults({ own, currentId, onPlay, counted }: {
  own: readonly ReelPlace[]
  currentId: string
  onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void
  counted: boolean
}) {
  const queries = useQueries({ queries: own.map((p) => followQuery({ target_type: 'place', target_id: p.id })) })
  if (queries.some((q) => q.isPending)) return <PanelSkeleton className={DARK_LOADING} what="your towns’ clips" minHeight={240} />
  if (queries.every((q) => q.isError)) {
    return <LoadError className="!text-stone-200" what="your towns’ clips" onRetry={() => queries.forEach((q) => void q.refetch())} />
  }
  const byReel = new Map<string, ReelClip>()
  for (const q of queries) {
    for (const item of q.data?.items ?? []) {
      if (!byReel.has(item.reel_id)) byReel.set(item.reel_id, item)
    }
  }
  const ordered = interleave(queries.map((q) => clipsOf(q.data)))
  const clips = ordered.map((r) => byReel.get(r.id)).filter((c): c is ReelClip => Boolean(c))
  const total = queries.reduce((n, q) => n + (q.data?.total ?? 0), 0)
  const label = placesName(own)
  if (clips.length === 0) {
    return (
      <>
        <p role="status" className="mb-2 text-sm text-stone-300">No clips from {label} yet. Showing clips from everywhere.</p>
        <Results choice={null} currentId={currentId} onPlay={onPlay} counted={counted} />
      </>
    )
  }
  const placeChoice: ReelChoice | null = own.length === 1 ? { kind: 'place', value: own[0]!.id } : null
  return (
    <>
      <div className="mb-3 flex min-h-[44px] items-center justify-between gap-3">
        <p role="status" data-testid="search-own-heading" className="m-0 text-[15px] font-semibold text-stone-200">
          Clips from {label} · {clipCount(total || clips.length)}
        </p>
      </div>
      <ul aria-label={`Clips from ${label}`} className="m-0 grid list-none grid-cols-1 gap-3 p-0 sm:grid-cols-2 xl:grid-cols-3">
        {clips.map((c, i) => (
          <SearchClipCard key={c.reel_id} clip={c} currentId={currentId} onPlay={(reel) => onPlay(placeChoice, i, reel)} />
        ))}
      </ul>
    </>
  )
}

/** What was found for one choice, or with none the main feed. `counted`: the main feed's number is already on the panel. */
function Results({ choice, topicName, currentId, onPlay, counted = false }: {
  choice: ReelChoice | null
  topicName?: string
  currentId: string
  onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void
  counted?: boolean
}) {
  const q = useInfiniteQuery(choiceFeed(choice))
  if (q.isPending) return <PanelSkeleton className={DARK_LOADING} what="the clips" minHeight={240} />
  if (!q.data) return <LoadError className="!text-stone-200" what="the clips" onRetry={() => void q.refetch()} />
  const total = q.data.pages[0]?.total ?? 0
  if (total === 0) return choice ? <div role="status"><NoClips words={topicName ?? choice.value} /></div> : <p className="text-[15px] text-stone-200">No clips to show yet.</p>
  // As Reels counts them, so a result opens at its own number.
  const clips = q.data.pages.flatMap((p) => p.items).filter((c) => reelFromClip(c))
  const label = topicName ?? choice?.value
  return (
    <>
      {!(counted && !choice) && (
        <div className="mb-3 flex min-h-[44px] items-center justify-between gap-3">
          <p role="status" className="m-0 text-[15px] font-semibold text-stone-200">
            {choice ? (topicName ? `${topicName} · ${clipCount(total)}` : clipCount(total)) : `All ${clipCount(total)}`}
          </p>
          {choice && label && <PlayAll count={total} of={`clips for ${label}`} onPress={() => onPlay(choice)} />}
        </div>
      )}
      <ul aria-label="Clips found" className="m-0 grid list-none grid-cols-1 gap-3 p-0 sm:grid-cols-2 xl:grid-cols-3">
        {clips.map((c, i) => (
          <SearchClipCard
            key={c.reel_id}
            clip={c}
            currentId={currentId}
            onPlay={(reel) => onPlay(choice, i, reel)}
            search={choice?.kind === 'q' ? choice.value : undefined}
          />
        ))}
      </ul>
      {q.isFetchNextPageError && <p role="status" className="mt-3 text-sm text-stone-200">The next clips could not be loaded. Please try again.</p>}
      {q.hasNextPage && <button type="button" onClick={() => void q.fetchNextPage()} {...busyProps(q.isFetchingNextPage, more)}>Show more</button>}
    </>
  )
}

export default function ReelSearch({ start = '', initialTopic = null, currentId, onPlay, onClose, everywhere = false, own }: {
  /** The words already searched, when the reader comes back to change them. */
  start?: string
  /** A topic already active when reopening search. */
  initialTopic?: string | null
  /** The clip the reader was on. */
  currentId: string
  /** A result, or "Play all" with no result. A null choice is the main feed. */
  onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void
  onClose: () => void
  /** A reader with a town: the panel offers everyone's clips. */
  everywhere?: boolean
  /** The reader's own towns: shown first when nothing is typed or filtered (#5834). */
  own?: readonly ReelPlace[]
}) {
  const [typed, setTyped] = useState(start)
  const [asked, setAsked] = useState(start.trim())
  const [selectedTopic, setSelectedTopic] = useState<string | null>(initialTopic)
  const field = useRef<HTMLInputElement>(null)
  const { data: overview } = useReelsOverview(null, undefined)
  useEffect(() => {
    field.current?.focus()
  }, [])
  useEffect(() => {
    const timer = setTimeout(() => setAsked(typed.trim()), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [typed])
  const choice = activeSearchChoice(asked, selectedTopic)
  const topicName = selectedTopic ? overview?.topics?.find((t) => t.slug === selectedTopic)?.name : undefined
  const showOwnFirst = !choice && Boolean(own && own.length > 0)
  return (
    <section
      aria-label="Search reels"
      className="flex min-h-0 flex-1 flex-col overflow-x-hidden text-white"
      data-testid="reel-search"
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
      }}
    >
      <form
        role="search"
        className="flex shrink-0 items-center gap-2 border-b border-stone-800 px-3 py-2 lg:px-0"
        onSubmit={(e) => {
          e.preventDefault()
          setSelectedTopic(null)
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
            onChange={(e) => {
              setTyped(e.target.value)
              if (selectedTopic && e.target.value.trim().length >= 2) setSelectedTopic(null)
            }}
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
      {/* Phone: single vertical scroll. Desktop (>= 1024 px): two independent dark-scrolled panes (topics left, card grid right). */}
      <div className={`min-h-0 flex-1 overflow-y-auto overflow-x-hidden overscroll-contain px-3 pb-4 pt-3 lg:flex lg:gap-6 lg:overflow-hidden lg:px-0 ${DARK_SCROLL}`} tabIndex={-1}>
        <aside className={`lg:w-72 lg:shrink-0 lg:overflow-y-auto lg:overflow-x-hidden lg:pr-2 ${DARK_SCROLL}`}>
          {everywhere && <Everywhere onPress={() => onPlay(null)} />}
          <Topics words={typed.trim()} selected={selectedTopic} onPress={(slug) => setSelectedTopic((cur) => toggleSearchTopic(cur, slug))} />
        </aside>
        <div className={`min-w-0 flex-1 lg:overflow-y-auto lg:overflow-x-hidden lg:pr-1 ${DARK_SCROLL}`}>
          {showOwnFirst ? (
            <OwnTownResults own={own!} currentId={currentId} onPlay={onPlay} counted={everywhere} />
          ) : (
            <Results key={choice ? choiceKey(choice) : 'all'} choice={choice} topicName={topicName} currentId={currentId} onPlay={onPlay} counted={everywhere} />
          )}
        </div>
      </div>
    </section>
  )
}
