// Find your town (#5601, from the prototype of 2026-12-29): one box for a city, a county or a ZIP code, and Use my location
// beside it. The towns come from the search the header uses (#5568). Looking opens a town's page and keeps nothing: the
// town isn't saved or followed, no email is asked for, and the location goes in one request body.
import { useEffect, useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { MapPinIcon } from '@heroicons/react/24/outline'
import { townsKey, usePaused, useTownOffers } from '../../hooks/useSearchSuggestions'
import { typedZip } from '../../utils/findMyTown'
import { looksLikeStreetAddress, NO_STREET_ADDRESS } from '../../utils/resolvePlace'
import { lookForTown, lookHere, LOOKUP_FAILED, NO_SUCH_PLACE, townsTitle, type Look } from '../../utils/findYourTown'
import { optionKey, stepOption, type PanelGroup, type PanelOption } from '../../utils/searchPanel'
import { fetchTowns } from '../../utils/townSuggestions'
import SearchPanel from '../search/SearchPanel'

// eslint-disable-next-line react-refresh/only-export-components
export const BOX_WORDS = 'City, county or ZIP code'
// eslint-disable-next-line react-refresh/only-export-components
export const LOOKING_KEEPS_NOTHING =
  'Searching or using your location doesn’t follow or save a town, and it turns on no email. You can do both on the town’s page.'
// eslint-disable-next-line react-refresh/only-export-components
export const LOCATION_USE = 'Your location goes to the U.S. Census Bureau for this one answer. We don’t store it.'
const LOOKING = 'Finding your town…'

function CrosshairIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <path d="M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v3M12 19v3M2 12h3M19 12h3" />
    </svg>
  )
}

export default function FindTown({ title, line, openAt = (url) => url }: {
  title: string
  line: string
  /** Where a chosen town opens, when the reader came for one of its tabs. */
  openAt?: (url: string) => string
}) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const id = useId()
  const box = useRef<HTMLInputElement>(null)
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [highlighted, setHighlighted] = useState<string | null>(null)
  /** What a finished question came back with, until the reader types again. */
  const [answer, setAnswer] = useState<PanelGroup | null>(null)
  const [note, setNote] = useState('')
  // Which question is the latest. An answer that comes after the reader has typed on, or left the page, moves nobody.
  const latest = useRef(0)
  useEffect(() => () => void (latest.current += 1), [])

  const paused = usePaused(query)
  const offers = useTownOffers(query, paused, true)
  const offered = offers.offered ?? []
  const groups: PanelGroup[] = answer ? [answer] : offered.length > 0 ? [{ title: townsTitle(offered, query), options: offered }] : []
  const options = groups.flatMap((g) => g.options)
  const active = options.findIndex((o) => optionKey(o) === highlighted)
  const loading = !answer && query.trim().length >= 2 && offers.looking
  const expanded = open && (options.length > 0 || loading)

  const go = (url: string) => {
    setNote('')
    setOpen(false)
    navigate(openAt(url))
  }
  /** `pressed`: Enter asked, so the first of several towns is highlighted and Enter again opens it. */
  const take = (look: Look, pressed: boolean) => {
    if (look.kind === 'open') return go(look.url)
    setNote(look.kind === 'say' ? look.line : '')
    if (look.kind === 'choose') {
      setAnswer({ title: look.title, options: look.options })
      setHighlighted(pressed ? optionKey(look.options[0]!) : null)
      setOpen(true)
    }
  }
  const ask = (question: (current: () => boolean) => Promise<Look | null>, pressed = true) => {
    const mine = (latest.current += 1)
    const current = () => mine === latest.current
    setNote(LOOKING)
    void question(current)
      .catch((): Look => ({ kind: 'say', line: LOOKUP_FAILED }))
      .then((look) => {
        if (look && current()) take(look, pressed)
      })
  }
  const askWords = (words: string, pressed: boolean) =>
    ask(
      () => lookForTown(words, (t) => queryClient.fetchQuery({ queryKey: townsKey(t), queryFn: () => fetchTowns(t), staleTime: 5 * 60_000 })),
      pressed,
    )

  // A whole ZIP is a finished question. One our table doesn't hold (PO boxes only) is looked up at once, with no button to press.
  const unknownZip = offers.none && typedZip(query) ? query : null
  useEffect(() => {
    if (unknownZip) askWords(unknownZip, false)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [unknownZip])

  const said =
    note ||
    (looksLikeStreetAddress(query) ? NO_STREET_ADDRESS : offers.failed ? LOOKUP_FAILED : offers.none && !unknownZip ? NO_SUCH_PLACE : '')

  return (
    <section className="rounded-xl border border-gray-200 bg-white p-4 sm:p-5" data-testid="find-town">
      <h1 className="text-3xl font-bold text-gray-900">{title}</h1>
      <p className="mt-2 text-base text-gray-900">{line}</p>
      <form
        role="search"
        aria-label={title}
        className="mt-4 flex flex-col gap-2.5 sm:flex-row"
        onSubmit={(e) => {
          e.preventDefault()
          const chosen: PanelOption | undefined = expanded ? options[active] : undefined
          if (chosen) return go(chosen.url!)
          askWords(query, true)
        }}
      >
        <div className="relative min-w-0 flex-1">
          <MapPinIcon className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-teal-700" aria-hidden="true" />
          <input
            ref={box}
            type="text"
            role="combobox"
            aria-label={BOX_WORDS}
            aria-expanded={expanded}
            aria-controls={expanded ? `${id}-towns` : undefined}
            aria-autocomplete="list"
            aria-activedescendant={expanded && active >= 0 ? `search-preview-opt-${active}` : undefined}
            aria-describedby={`${id}-keeps`}
            autoComplete="off"
            enterKeyHint="search"
            placeholder={BOX_WORDS}
            data-testid="find-town-input"
            value={query}
            onChange={(e) => {
              latest.current += 1
              setQuery(e.target.value)
              setAnswer(null)
              setNote('')
              setHighlighted(null)
              setOpen(true)
            }}
            onFocus={() => setOpen(true)}
            onClick={() => setOpen(true)}
            onBlur={() => setOpen(false)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') return setOpen(false)
              if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
              e.preventDefault()
              setOpen(true)
              setHighlighted(stepOption(options, highlighted, e.key === 'ArrowDown' ? 1 : -1))
            }}
            className="min-h-[48px] w-full rounded-lg border border-gray-500 bg-white pl-11 pr-3 text-base text-gray-900 placeholder:text-gray-600 focus:border-teal-700 focus:outline-none focus:ring-2 focus:ring-teal-700"
          />
          {expanded && (
            <SearchPanel
              id={`${id}-towns`}
              label="Towns"
              groups={groups}
              active={active}
              loading={loading}
              onPick={(option) => go(option.url!)}
              onClear={() => {}}
            />
          )}
        </div>
        <button
          type="button"
          onClick={() => {
            setOpen(false)
            ask(lookHere)
          }}
          aria-describedby={`${id}-keeps`}
          data-testid="find-town-location"
          className="inline-flex min-h-[48px] shrink-0 items-center justify-center gap-2 rounded-lg border border-teal-700 bg-white px-4 text-base font-bold text-teal-800 hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-900"
        >
          <CrosshairIcon />
          Use my location
        </button>
      </form>
      <p role="status" className={said ? 'mt-3 text-base font-semibold text-gray-900' : 'sr-only'} data-testid="find-town-said">
        {said}
      </p>
      <p id={`${id}-keeps`} className="mt-2.5 text-sm text-gray-700">
        {LOOKING_KEEPS_NOTHING} {LOCATION_USE}
      </p>
    </section>
  )
}
