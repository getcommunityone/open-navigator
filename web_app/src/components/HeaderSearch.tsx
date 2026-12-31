// The header's search box (owner's design, 2026-12-26): the words, and a drop-down of types and suggestions. It
// searches the reader's place when there is one, and the whole country otherwise. On Home the same box is drawn in the
// band at the top of the page instead of the header (#5484), so Home has one search box.
import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { MagnifyingGlassIcon } from '@heroicons/react/24/outline'
import { useTopicStories } from '../hooks/useTopicStories'
import { useSearchSuggestions, townsKey } from '../hooks/useSearchSuggestions'
import { formatKindCount, useHeaderSearchCounts, type KindCounts } from '../hooks/useHeaderSearchCounts'
import { internalMeetingUrl } from '../lib/meetingHref'
import { expandStateName } from '../utils/formatters'
import { typedZip } from '../utils/findMyTown'
import { addRecent, clearRecent, readRecent } from '../utils/recentSearches'
import { optionKey, stepOption, type PanelOption } from '../utils/searchPanel'
import type { SearchPlace } from '../utils/searchSection'
import { fetchTowns, townToOpen } from '../utils/townSuggestions'
import SearchPanel from './search/SearchPanel'

/** What the reader can look for, and the search page's own filter for each. */
export const LOOKING_FOR = [
  // Government officials only ('leaders', contact_official); never 'persons'.
  { id: 'officials', label: 'Officials', params: { types: 'leaders' } },
  { id: 'meetings', label: 'Meetings', params: { types: 'meetings' } },
  { id: 'events', label: 'Events', params: { types: 'events' } },
  { id: 'decisions', label: 'Decisions', params: { types: 'decisions' } },
  { id: 'towns', label: 'Towns', params: { types: 'jurisdictions' } },
  { id: 'topics', label: 'Topics', params: { types: 'topics' } },
  { id: 'nonprofits', label: 'Nonprofits', params: { types: 'organizations', org_type: 'nonprofit' } },
] as const

export type LookingFor = 'all' | (typeof LOOKING_FOR)[number]['id']

const heading = 'text-sm font-bold text-stone-600'
const chip = 'min-h-[40px] rounded-full border px-4 text-sm font-semibold'

/**
 * The ZIP to hand to the town lookup in place of a search, or null. A ZIP names a town, so it is handed over only by a box
 * that takes one (`takesZip`) and only while the reader is looking for anything or for towns: "35401" under Meetings stays
 * a search for those words.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function zipHandOff(query: string, kind: LookingFor, takesZip: boolean): string | null {
  return takesZip && (kind === 'all' || kind === 'towns') ? typedZip(query) : null
}

/**
 * What pressing Search (or Enter) does, in order, kept apart from the form so the order is tested:
 * - `pick`: a suggestion is highlighted in the open drop-down, so that one opens;
 * - `zip`: the words are a ZIP and this box hands ZIPs to the town lookup;
 * - `focus`: nothing to search for (no words and no type), so the box takes the cursor and shows its suggestions;
 * - `search`: the words, or the chosen type alone.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function submitAction(o: { query: string; kind: LookingFor; takesZip: boolean; highlighted: boolean }):
  | { do: 'pick' }
  | { do: 'zip'; zip: string }
  | { do: 'focus' }
  | { do: 'search'; words: string } {
  if (o.highlighted) return { do: 'pick' }
  const zip = zipHandOff(o.query, o.kind, o.takesZip)
  if (zip) return { do: 'zip', zip }
  const words = o.query.trim()
  if (!words && o.kind === 'all') return { do: 'focus' }
  return { do: 'search', words }
}

/** The topic a search starts on (#5252): the page's own, when a type that can be held to a topic is picked with no words typed. */
// eslint-disable-next-line react-refresh/only-export-components
export function startTopic(words: string, kind: LookingFor, topicId?: number): number | null {
  return !words && (kind === 'meetings' || kind === 'decisions') ? (topicId ?? null) : null
}

/** The type a search is kept to, as one button that takes it off; nothing while the reader searches everything. */
export function ChosenType({ kind, onClear }: { kind: LookingFor; onClear: () => void }) {
  const choice = LOOKING_FOR.find((o) => o.id === kind)
  if (!choice) return null
  return (
    <button type="button" className="search-kind" data-testid="search-kind" aria-label={`Searching ${choice.label}. Search everything instead`} onClick={onClear}>
      {choice.label}
      <span aria-hidden="true">×</span>
    </button>
  )
}

/** The "Search by type" chip buttons inside the open search panel, with live counts when available (#5884). */
export function TypeChips({
  kind,
  counts,
  onChoose,
}: {
  kind: LookingFor
  counts: KindCounts
  onChoose: (next: LookingFor) => void
}) {
  return (
    <div className="px-4 pb-3 pt-1">
      <div className="flex items-center justify-between">
        <span className={heading}>Search by type</span>
        <button type="button" onClick={() => onChoose('all')} aria-pressed={kind === 'all'} className="min-h-[32px] text-sm font-bold text-teal-700 hover:underline">
          All
        </button>
      </div>
      <div role="group" aria-label="Search by type" className="mt-2 flex flex-wrap gap-2">
        {LOOKING_FOR.map((o) => {
          const count = formatKindCount(counts[o.id])
          const active = kind === o.id
          return (
            <button
              key={o.id}
              type="button"
              aria-pressed={active}
              onClick={() => onChoose(o.id)}
              className={`${chip} ${active ? 'border-teal-700 bg-teal-700 text-white' : 'border-teal-200 bg-teal-50 text-teal-800 hover:bg-teal-100'}`}
            >
              {o.label}
              {count !== null && (
                <>
                  {' '}
                  <span className={active ? 'ml-1.5 font-normal text-white' : 'ml-1.5 font-normal text-teal-900'}>
                    {count}
                  </span>
                </>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

/** The words in the box before the reader types, in the header. */
// eslint-disable-next-line react-refresh/only-export-components
export const HEADER_SEARCH_WORDS = 'Search towns, meetings, officials…'

export default function HeaderSearch({
  place,
  variant = 'header',
  placeholder = HEADER_SEARCH_WORDS,
  onZip,
  onEdit,
  topicId,
}: {
  place: Partial<SearchPlace>
  /** The topic of the page the box is on, if it has one. */
  topicId?: number
  /** `hero`: the box in the band at the top of Home, styled there, with the word Search on its button. */
  variant?: 'header' | 'hero'
  placeholder?: string
  /** A ZIP is a town, not words to search for: when set, a typed ZIP is handed over here and no search runs. */
  onZip?: (zip: string) => void
  /** The reader changed the words, so an answer shown for the old ones no longer fits. */
  onEdit?: () => void
}) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  // Which Enter is the latest: a town that comes back after the reader typed on, or left, opens nothing.
  const latest = useRef(0)
  useEffect(() => () => void (latest.current += 1), [])
  const box = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [highlighted, setHighlighted] = useState<string | null>(null)
  const [recent, setRecent] = useState(readRecent)
  const [kind, setKind] = useState<LookingFor>('all')
  const choice = LOOKING_FOR.find((o) => o.id === kind)
  const { live } = useTopicStories()
  const { stateCode, city, countyFips } = place
  const { panel, loading } = useSearchSuggestions({
    query,
    open,
    recent,
    scope: kind === 'towns' ? {} : { stateCode, city, countyFips },
    types: choice ? [choice.params.types] : undefined,
  })
  const typing = query.trim().length >= 2
  // Before typing, the suggestions are the topic chips below; only what was searched before stays as rows.
  const groups = typing ? panel : panel.filter((g) => !g.title?.startsWith('Try searching'))
  const options = groups.flatMap((group) => group.options)
  const active = options.findIndex((o) => optionKey(o) === highlighted)
  const expanded = open
  const kindCounts = useHeaderSearchCounts({ place, enabled: expanded && !typing })
  // The topics we have stories for, from our own catalogue; none until it loads.
  const suggested = live.slice(0, 5).map((s) => s.title)
  const where = city || (stateCode ? expandStateName(stateCode) || stateCode : '')

  const close = () => {
    setOpen(false)
    setHighlighted(null)
  }
  /** Choose a type, and go back to the words. */
  const chooseKind = (next: LookingFor) => {
    setKind(next)
    box.current?.focus()
  }
  const searchFor = (words: string) => {
    const params = new URLSearchParams(words ? { q: words } : {})
    // Looking for towns searches every place.
    if (kind !== 'towns') {
      if (stateCode) params.set('state', stateCode)
      if (countyFips) params.set('county_fips', countyFips)
      else if (city) params.set('city', city)
    }
    // With words the chosen type is the list that opens, beside every other kind that matched (#5568); without words it is
    // the only kind asked for.
    for (const [key, value] of Object.entries(choice?.params ?? {})) params.set(words && key === 'types' ? 'tab' : key, value)
    const topic = startTopic(words, kind, topicId)
    if (topic) params.set('topic_id', String(topic))
    if (words) setRecent(addRecent({ label: words }))
    setQuery('')
    navigate(`/search?${params}`)
  }
  const pick = (option: PanelOption) => {
    close()
    if (option.url) {
      setRecent(addRecent({ label: option.label, url: option.url, kind: option.kind }))
      setQuery('')
      const url = internalMeetingUrl(option.url) || option.url
      if (/^https?:\/\//i.test(url)) window.open(url, '_blank', 'noopener,noreferrer')
      else navigate(url)
    } else if (option.words) searchFor(option.words)
  }

  /** "stockbridge, ga" is a town, wherever the reader is: its page opens. Any other words are searched for (#5806). */
  const searchOrOpenTown = async (words: string) => {
    const mine = (latest.current += 1)
    const town = kind === 'all' || kind === 'towns'
      ? await townToOpen(words, (t) => queryClient.fetchQuery({ queryKey: townsKey(t), queryFn: () => fetchTowns(t), staleTime: 5 * 60_000 }))
      : null
    if (mine !== latest.current) return
    if (town) pick(town)
    else searchFor(words)
  }

  return (
    <form
      role="search"
      className={variant === 'hero' ? 'hh-search' : 'sh-search'}
      data-testid={variant === 'hero' ? 'home-hero-search' : undefined}
      data-kind={kind}
      // Tab goes on from the words into the panel, so the types are reached without a mouse; leaving the box closes it.
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) close()
      }}
      onKeyDown={(e) => {
        if (e.key !== 'Escape' || !expanded) return
        box.current?.focus()
        close()
      }}
      onSubmit={(e) => {
        e.preventDefault()
        const chosen = options[active]
        const action = submitAction({ query, kind, takesZip: Boolean(onZip), highlighted: Boolean(expanded && chosen) })
        if (action.do === 'pick') return pick(chosen!)
        if (action.do === 'focus') return box.current?.focus()
        close()
        if (action.do === 'zip') return onZip?.(action.zip)
        void searchOrOpenTown(action.words)
      }}
    >
      {/* A chosen type shows here as one button that takes it off; the types themselves are in the panel below (#5817). */}
      <ChosenType kind={kind} onClear={() => chooseKind('all')} />
      <input
        ref={box}
        type="text"
        role="combobox"
        // In the band the words in the box say what it takes, so the name read aloud says them too.
        aria-label={variant === 'hero' ? `${placeholder}. Searches ${where || 'the whole country'}` : `Search ${where || 'the whole country'}`}
        aria-expanded={expanded}
        aria-autocomplete="list"
        aria-activedescendant={active >= 0 ? `search-preview-opt-${active}` : undefined}
        autoComplete="off"
        placeholder={placeholder}
        value={query}
        onChange={(e) => {
          latest.current += 1
          setQuery(e.target.value)
          setOpen(true)
          setHighlighted(null)
          onEdit?.()
        }}
        onFocus={() => setOpen(true)}
        onClick={() => setOpen(true)}
        onKeyDown={(e) => {
          if (!expanded || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp')) return
          e.preventDefault()
          setHighlighted(stepOption(options, highlighted, e.key === 'ArrowDown' ? 1 : -1))
        }}
      />
      <button type="submit" aria-label={variant === 'hero' ? undefined : 'Run search'}>
        {variant === 'hero' ? 'Search' : <MagnifyingGlassIcon aria-hidden="true" className="h-5 w-5" />}
      </button>
      {expanded && (
        <SearchPanel
          groups={groups}
          // Once the reader types, what matches comes first; a chosen type stays beside the words.
          header={!typing && <TypeChips kind={kind} counts={kindCounts} onChoose={chooseKind} />}
          footer={
            !typing && suggested.length > 0 && (
              <div className="border-t border-stone-200 px-4 pb-2 pt-3">
                <span className={heading}>Suggested searches{where ? ` · ${where}` : ''}</span>
                <div className="mt-2 flex flex-wrap gap-2">
                  {suggested.map((words) => (
                    <button key={words} type="button" onClick={() => { close(); searchFor(words) }} className={`${chip} border-transparent bg-stone-100 text-stone-800 hover:bg-stone-200`}>
                      {words}
                    </button>
                  ))}
                </div>
              </div>
            )
          }
          active={active}
          loading={loading}
          onPick={pick}
          onClear={() => {
            clearRecent()
            setRecent([])
          }}
        />
      )}
    </form>
  )
}
