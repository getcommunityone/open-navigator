import { useState, type FormEvent, type MouseEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Search } from 'lucide-react'
import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
import HomeYourTown from './HomeYourTown'

export interface HomeTown {
  stateCode: string
  /** A city, or a county for a reader outside any city. */
  name: string
  /** Its record, when the reader's saved place has one: the name alone can fit two towns. */
  id?: string
}

function withId(town: HomeTown, saved: Partial<LocationData> | null): HomeTown {
  const id = savedPlaceId(saved, town.stateCode, town.name)
  return id ? { ...town, id } : town
}

/**
 * The reader's town on home (#4138): the address's place, else the saved one; null for National, for a whole state and for a
 * first visit. A state the map is drilled into is not the reader's town, so it never changes this block.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function homeTown(
  params: URLSearchParams,
  saved: Partial<LocationData> | null,
): HomeTown | null {
  if (params.get('scope') === 'national') return null
  const urlState = (params.get('state') ?? '').trim().toUpperCase()
  if (urlState.length === 2) {
    const city = (params.get('city') ?? '').trim()
    return city ? withId({ stateCode: urlState, name: city }, saved) : null
  }
  const stateCode = (saved?.state ?? '').trim().toUpperCase()
  const name = (saved?.city ?? '').trim() || (saved?.county ?? '').trim()
  return stateCode.length === 2 && name ? withId({ stateCode, name }, saved) : null
}

export interface HomeHeroTopic {
  slug: string
  title: string
}

const EXAMPLE_QUERIES: HomeHeroTopic[] = [
  { slug: 'data-centers', title: 'Data centers' },
  { slug: 'homelessness-and-shelters', title: 'Homelessness and shelters' },
  { slug: 'traffic-safety', title: 'Traffic safety' },
  { slug: 'short-term-rentals', title: 'Short-term rentals' },
]

/** The search for `term`, keeping the place home carries (`query`, e.g. `?state=AL&city=Mobile`). The results open in home's own search section (#5277). */
// eslint-disable-next-line react-refresh/only-export-components
export function searchPath(query: string, term: string): string {
  const params = new URLSearchParams(query)
  const q = term.trim()
  if (q) params.set('q', q)
  const search = params.toString()
  return `/${search ? `?${search}` : ''}#search`
}

/**
 * The top of home (`/`). A reader with a town sees its stories and what's coming up first (#5274). With no town, home
 * opens on the search-first front door (#5138): a universal question and a search bar, with the map below.
 */
export default function HomeHero({
  town,
  query = '',
  topics,
  compact = false,
}: {
  town: HomeTown | null
  query?: string
  topics?: readonly HomeHeroTopic[]
  /** At the top of the feed's column: smaller, with no band behind it. */
  compact?: boolean
}) {
  const [term, setTerm] = useState('')
  const navigate = useNavigate()

  if (town) {
    return (
      <section className="border-b border-gray-200 bg-white" data-testid="home-hero">
        <div className="mx-auto max-w-6xl px-4 pb-4 pt-4 sm:px-6 sm:pt-6">
          <HomeYourTown key={`${town.stateCode}|${town.name}`} town={town} />
        </div>
      </section>
    )
  }

  const chips = (topics && topics.length > 0 ? topics : EXAMPLE_QUERIES).slice(0, 6)

  /** The mark makes a search section already named in the address move into view again (#5385). */
  const search = (value: string) => navigate(searchPath(query, value), { state: { searchJump: Date.now() } })
  const onSubmit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    search(term)
  }
  const onChip = (value: string) => (e: MouseEvent<HTMLAnchorElement>) => {
    // A modified click opens the link as the browser would.
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
    e.preventDefault()
    search(value)
  }

  return (
    <section
      className={compact ? undefined : 'border-b border-stone-200 bg-[#fafaf9]'}
      aria-labelledby="home-search-hero-h"
      data-testid="home-hero"
    >
      <div className={compact ? 'mx-auto max-w-3xl text-center' : 'mx-auto max-w-3xl px-4 py-8 text-center sm:px-6 sm:py-10'}>
        <h1
          id="home-search-hero-h"
          className={`font-display text-balance font-bold leading-tight text-stone-900 ${compact ? 'text-2xl sm:text-3xl' : 'text-3xl sm:text-5xl'}`}
        >
          What is your local government deciding?
        </h1>
        <p className="mx-auto mt-2.5 max-w-2xl text-pretty text-base leading-snug text-stone-600 sm:text-lg">
          Search recorded meetings, votes, and quotes from local councils — free, from CommunityOne, a nonprofit.
        </p>

        <form
          onSubmit={onSubmit}
          role="search"
          aria-label="Search local government records"
          className="mx-auto mt-6 flex max-w-2xl items-center gap-2 rounded-xl border border-stone-300 bg-white p-1.5 shadow-sm focus-within:border-teal-700 focus-within:ring-2 focus-within:ring-teal-700/20"
        >
          <Search className="ml-2.5 h-5 w-5 shrink-0 text-stone-400" aria-hidden="true" />
          <input
            type="search"
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            placeholder="Search a town, official, meeting, or issue…"
            aria-label="Search a town, official, meeting, or issue"
            className="min-w-0 flex-1 bg-transparent px-2 py-2 text-base text-stone-900 placeholder:text-stone-400 focus:outline-none"
          />
          <button
            type="submit"
            className="shrink-0 rounded-lg bg-teal-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-teal-800 focus:outline-none focus:ring-2 focus:ring-teal-700 focus:ring-offset-1"
          >
            Search
          </button>
        </form>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-sm text-stone-600" data-testid="home-search-examples">
          <span className="font-medium text-stone-500">Try:</span>
          {chips.map((topic) => (
            <Link
              key={topic.slug}
              to={searchPath(query, topic.title)}
              onClick={onChip(topic.title)}
              className="rounded-full border border-stone-300 bg-white px-3 py-1 text-xs font-medium text-stone-700 no-underline transition-colors hover:border-teal-700 hover:text-teal-800"
            >
              {topic.title}
            </Link>
          ))}
        </div>

        <Link
          to={`/stories${query}`}
          className="mt-2 inline-flex min-h-[44px] items-center text-sm font-medium text-teal-800 underline underline-offset-4 hover:text-teal-900"
        >
          Explore data stories&nbsp;<span aria-hidden="true">→</span>
        </Link>
      </div>
    </section>
  )
}
