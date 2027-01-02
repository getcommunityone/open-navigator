// "Search reels" (#5589, #5834), in the card's place: the reader's towns and every topic with their clip counts, and the clips of the
// one that is on, or of the words typed. Pressing one filters the clips here; pressing it again clears it. "Play all" makes them
// the list Reels plays, and a clip opens at its own number in it. A reader with a town starts on their own (#5637).
// From 1024 px the choices are a column at the left and the clips a grid of pictures beside it.
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { useInfiniteQuery } from '@tanstack/react-query'
import { Search } from 'lucide-react'
import { choiceKey, clipCount, SEARCH_MAX, SEARCH_MIN, type ReelChoice } from '../../utils/reelChoice'
import { reelFromClip, type Reel, type ReelPlace } from '../../utils/reels'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { busyProps } from '../loading/words'
import { DARK_LOADING } from './map/mapColors'
import MomentRow from './map/MomentRow'
import { useReelsOverview } from './map/useReelsOverview'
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

const choiceButton = (on: boolean, line: boolean) =>
  `min-h-[44px] items-center justify-between gap-3 border px-4 py-2 text-left text-[15px] font-bold lg:flex lg:w-full lg:rounded-lg lg:px-3 ${line ? 'flex w-full rounded-xl' : 'inline-flex rounded-full'} ${on ? 'border-teal-300 bg-[#0f766e] text-white' : 'border-[#2c3a38] bg-[#16211f] text-teal-100 hover:bg-[#29403c]'}`

/** One choice with its number of clips. `line`: a line of its own on a phone too. `hidden`: on a phone, until all are asked for. */
function Choice({ name, count, on, line = false, hidden = false, testid, onPress }: { name: string; count?: number; on: boolean; line?: boolean; hidden?: boolean; testid: string; onPress: () => void }) {
  return (
    <li className={line ? 'w-full' : hidden ? 'hidden lg:block lg:w-full' : 'lg:w-full'}>
      <button type="button" aria-pressed={on} onClick={onPress} data-testid={testid} className={choiceButton(on, line)}>
        <span>{name}</span>{' '}
        {count !== undefined && <span className={`shrink-0 text-sm font-semibold ${on ? 'text-white' : 'text-stone-300'}`}>{line ? clipCount(count) : count.toLocaleString('en-US')}<span className="sr-only">{line ? '' : count === 1 ? ' clip' : ' clips'}</span></span>}
      </button>
    </li>
  )
}

/** How many topics a phone shows before "All topics", so the clips are in view under them. A computer shows them all. */
const PHONE_TOPICS = 4
const group = 'm-0 flex list-none flex-wrap gap-2 p-0 lg:flex-col lg:flex-nowrap lg:gap-1.5'
const over = 'mb-1.5 mt-4 font-sans text-[13px] font-semibold text-stone-300 first:mt-0'

/** The reader's towns, everyone's clips, then the topics: all of them, or with words typed those whose name has the words. */
export function Choices({ towns, topics, total, words, on, onPick }: {
  /** The reader's own that have a clip. */
  towns: readonly { id: string; name: string; count: number }[]
  topics: readonly { slug: string; name: string; moments: number }[]
  /** Everyone's clips. Left out for a reader with no town: theirs is that list already. */
  total?: number
  words: string
  /** The choice that is on; null for everyone's clips; undefined while words are searched. */
  on: ReelChoice | null | undefined
    /** Undefined clears the choice: the clips the search opened on come back. */
  onPick: (choice: ReelChoice | null | undefined) => void
}) {
  const [all, setAll] = useState(false)
  const found = topics.filter((t) => t.name.toLowerCase().includes(words.toLowerCase()))
  const is = (kind: ReelChoice['kind'], value: string) => on?.kind === kind && on.value === value
  const pick = (to: ReelChoice | null | undefined) => {
    // The long list folds again, so a phone shows the clips that were just asked for.
    setAll(false)
    onPick(to)
  }
  // A topic that is on is never behind "All topics".
  const hidden = (slug: string, i: number) => !all && i >= PHONE_TOPICS && !is('topic', slug)
  return (
    <>
      {total !== undefined && (
        <ul aria-label="Whose clips" className={group}>
          {towns.map((t) => <Choice key={t.id} name={t.name} count={t.count} on={is('place', t.id)} line testid="reels-town" onPress={() => pick(is('place', t.id) ? null : { kind: 'place', value: t.id })} />)}
          <Choice name="Viral clips" on={is('viral', 'viral')} line testid="reels-viral" onPress={() => pick(is('viral', 'viral') ? null : { kind: 'viral', value: 'viral' })} />
          <Choice name="Both sides" on={is('side', 'side')} line testid="reels-sides" onPress={() => pick(is('side', 'side') ? null : { kind: 'side', value: 'side' })} />
          <Choice name="Clips from everywhere" count={total || undefined} on={on === null} line testid="reels-everywhere" onPress={() => pick(null)} />
        </ul>
      )}
      {found.length > 0 && (
        <>
          <h2 className={over}>Topics, from everywhere</h2>
          <ul aria-label="Topics" className={group}>
            {found.map((t, i) => (
              <Choice key={t.slug} name={t.name} count={t.moments} on={is('topic', t.slug)} hidden={hidden(t.slug, i)} testid="reels-topic" onPress={() => pick(is('topic', t.slug) ? undefined : { kind: 'topic', value: t.slug })} />
            ))}
          </ul>
          {!all && found.length > PHONE_TOPICS && <button type="button" onClick={() => setAll(true)} className="mt-1 min-h-[44px] text-[15px] font-bold text-teal-200 underline underline-offset-4 lg:hidden">All {found.length} topics</button>}
        </>
      )}
    </>
  )
}

/** What was found for one choice, or with none the main feed. */
function Results({ choice, name, currentId, onPlay }: { choice: ReelChoice | null; name: string; currentId: string; onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void }) {
  const q = useInfiniteQuery(choiceFeed(choice))
  if (q.isPending) return <PanelSkeleton className={DARK_LOADING} what="the clips" minHeight={240} />
  if (!q.data) return <LoadError className="!text-stone-200" what="the clips" onRetry={() => void q.refetch()} />
  const total = q.data.pages[0]?.total ?? 0
  if (total === 0) return choice?.kind === 'q' ? <div role="status"><NoClips words={choice.value} /></div> : <p role="status" className="text-[15px] text-stone-200">No clips to show yet.</p>
  // As Reels counts them, so a result opens at its own number.
  const clips = q.data.pages.flatMap((p) => p.items).filter((c) => reelFromClip(c))
  return (
    <>
      <div className="mb-2 flex min-h-[44px] items-center justify-between gap-3">
        <h2 role="status" className="m-0 font-sans text-[15px] font-bold leading-tight text-white lg:text-xl">{name} <span className="whitespace-nowrap font-semibold text-stone-300 lg:text-base">{clipCount(total)}</span></h2>
        <PlayAll count={total} of={choice?.kind === 'q' ? `clips for ${choice.value}` : name} onPress={() => onPlay(choice)} />
      </div>
      <ul aria-label="Clips found" className="m-0 grid list-none gap-2 p-0 lg:grid-cols-3 lg:gap-4 xl:grid-cols-4">
        {clips.map((c, i) => (
          <MomentRow key={c.reel_id} clip={c} currentId={currentId} onPlay={(reel) => onPlay(choice, i, reel)} search={choice?.kind === 'q' ? choice.value : undefined} note={null} showPlace still card placeFirst={choice?.kind === 'topic'} />
        ))}
      </ul>
      {q.isFetchNextPageError && <p role="status" className="mt-3 text-sm text-stone-200">The next clips could not be loaded. Please try again.</p>}
      {q.hasNextPage && <button type="button" onClick={() => void q.fetchNextPage()} {...busyProps(q.isFetchingNextPage, more)}>Show more</button>}
    </>
  )
}

/**
 * The choice that is on: the words typed, else the one pressed, else the first of the reader's towns that has a clip, else
 * everyone's (null). Undefined until the counts say which town that is.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function openingChoice(asked: string, pressed: ReelChoice | null | undefined, towns: readonly { id: string }[], counting: boolean): ReelChoice | null | undefined {
  if (asked.length >= SEARCH_MIN) return { kind: 'q', value: asked }
  if (pressed !== undefined) return pressed
  if (counting) return undefined
  return towns[0] ? { kind: 'place', value: towns[0].id } : null
}

const NO_TOWNS: readonly ReelPlace[] = []

export default function ReelSearch({ start = '', on, currentId, onPlay, onClose, towns, wholeCountry = false }: {
  /** The words already searched, when the reader comes back to change them. */
  start?: string
  /** The topic or town already on, when they come back to change that. */
  on?: ReelChoice
  /** The clip the reader was on. */
  currentId: string
  /** A result, or "Play all" with no result. A null choice is the main feed. */
  onPlay: (choice: ReelChoice | null, at?: number, reel?: Reel) => void
  onClose: () => void
  /** The reader's own, first in the list. */
  towns?: readonly ReelPlace[]
  /** A reader with a town: "Clips from everywhere" is a choice of its own. */
  wholeCountry?: boolean
}) {
  const [typed, setTyped] = useState(start)
  const [asked, setAsked] = useState(start.trim())
  const [pressed, setPressed] = useState<ReelChoice | null | undefined>(on)
  const field = useRef<HTMLInputElement>(null)
  const { data, isPending } = useReelsOverview(null, undefined)
  useEffect(() => {
    field.current?.focus()
  }, [])
  useEffect(() => {
    const timer = setTimeout(() => setAsked(typed.trim()), PAUSE_MS)
    return () => clearTimeout(timer)
  }, [typed])
  const counts = new Map((data?.towns ?? []).map((t) => [t.jurisdiction_id, t.moments]))
  const own = (towns ?? NO_TOWNS).flatMap((t) => (counts.get(t.id) ? [{ id: t.id, name: t.name ?? 'A place you follow', count: counts.get(t.id)! }] : []))
  const choice = openingChoice(asked, pressed, own, isPending && (towns ?? NO_TOWNS).length > 0)
  const name = !choice ? 'Everywhere'
    : choice.kind === 'q' ? `“${choice.value}”`
      : (choice.kind === 'place' ? own.find((t) => t.id === choice.value)?.name : data?.topics.find((t) => t.slug === choice.value)?.name) ?? 'Clips'
  const pick = (to: ReelChoice | null | undefined) => {
    setPressed(to)
    setTyped('')
    setAsked('')
  }
  return (
    <section
      aria-label="Search reels"
      className="flex min-h-0 flex-1 flex-col text-white [color-scheme:dark]"
      data-testid="reel-search"
      onKeyDown={(e) => {
        if (e.key === 'Escape') onClose()
      }}
    >
      <form
        role="search"
        className="flex shrink-0 items-center gap-1 px-3 py-1.5 lg:gap-3 lg:py-3"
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
            className="h-11 w-full rounded-full border border-stone-400 bg-[#292524] pl-10 pr-3 text-base text-white placeholder:text-stone-300 focus:outline focus:outline-2 focus:outline-offset-1 focus:outline-teal-300"
          />
        </span>
        <button type="button" onClick={onClose} className="min-h-[44px] shrink-0 rounded-lg px-3 text-[15px] font-bold hover:bg-[#292524]">Close</button>
      </form>
      {/* A phone scrolls it all as one. On a computer the choices and the clips each scroll, so neither is far from the other. */}
      <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 pb-4 pt-1 lg:grid lg:grid-cols-[280px_minmax(0,1fr)] lg:gap-6 lg:overflow-hidden" tabIndex={-1}>
        <div className="mb-3 lg:mb-0 lg:min-h-0 lg:overflow-y-auto lg:pr-2" data-testid="reel-choices">
          <Choices towns={own} topics={data?.topics ?? []} total={wholeCountry ? (data?.total ?? 0) : undefined} words={typed.trim()} on={asked.length >= SEARCH_MIN ? undefined : choice} onPick={pick} />
        </div>
        <div className="lg:min-h-0 lg:overflow-y-auto lg:pr-2" data-testid="reel-results">
          {choice === undefined ? <PanelSkeleton className={DARK_LOADING} what="the clips" minHeight={240} /> : <Results key={choice ? choiceKey(choice) : 'all'} choice={choice} name={name} currentId={currentId} onPlay={onPlay} />}
        </div>
      </div>
    </section>
  )
}
