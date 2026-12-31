import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopics } from '../../api/topics'
import { useSchoolsNamed } from '../../hooks/useSchoolsNamed'
import type { FilterChip } from '../../utils/searchUrl'
import { expandStateName } from '../../utils/formatters'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { COMMUNITY, fetchTowns, mayNameTown, townsNamed } from '../../utils/townSuggestions'

/**
 * A search that found nothing (#4267, #5568): what was searched for and where, then ways on. A wider place comes first,
 * because a town we hold few records for is the usual reason; then the towns whose name starts with the words, the topics
 * we follow, and choosing a town.
 */
export default function NothingFound({ q, state, city, chips, meetingsSearched, onWholeState, onNationwide, onClearAll }: {
  q: string
  state: string
  city: string
  /** The filters in force besides the place. */
  chips: FilterChip[]
  /** Optional count of searched meetings when a quoted exact-name search finds 0 mentions (#4366). */
  meetingsSearched?: number
  onWholeState: () => void
  onNationwide: () => void
  onClearAll: () => void
}) {
  const stateName = state ? expandStateName(state) || state : ''
  const where = city && state ? `${city}, ${state}` : stateName
  const isQuoted = q.includes('"')
  const showSearched = Boolean(isQuoted && typeof meetingsSearched === 'number' && meetingsSearched > 0)
  const place = new URLSearchParams({ ...(state ? { state } : {}), ...(city ? { city } : {}) }).toString()
  const topics = useQuery({ queryKey: ['search-topics-offered'], queryFn: () => fetchTopics(), staleTime: 60 * 60_000 })
  const towns = useQuery({
    queryKey: ['search-towns', q.trim().toLowerCase()],
    queryFn: () => fetchTowns(q),
    enabled: !isQuoted && q.trim().length >= 2 && mayNameTown(q),
    staleTime: 5 * 60_000,
  })
  // Over this box already (TownsNamed): held to one place, the towns with exactly this name (#5806); everywhere, a community (#5825).
  const others = (towns.data ?? []).filter((t) => !((state || t.kind === COMMUNITY) && townsNamed(q, [t]).length))
  const schools = useSchoolsNamed({ q, state, city })
  /** A town's or a school's card is over this box (TownsNamed, SchoolsNamed), so "Nothing found" would contradict it (#5832). */
  const offeredAbove = others.length < (towns.data?.length ?? 0) || (schools.data?.items.length ?? 0) > 0
  const button =
    'inline-flex min-h-[44px] items-center rounded-lg border border-teal-700 px-4 py-2 text-left text-sm font-semibold text-teal-800 hover:bg-teal-50'
  const chip =
    'inline-flex min-h-[44px] items-center rounded-full border border-stone-300 px-4 text-sm font-semibold text-gray-800 hover:border-teal-700'
  const link = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline underline-offset-4'
  const label = 'mt-5 text-sm font-semibold text-gray-900'
  return (
    <section
      className="rounded-2xl border border-stone-200 bg-white p-5 sm:p-6"
      aria-labelledby="nothing-found-h"
      data-testid="nothing-found"
    >
      <h2 id="nothing-found-h" className="font-display text-xl font-bold text-gray-900">
        {offeredAbove ? 'Nothing else found' : 'Nothing found'}{q ? ` for “${q}”` : ''}
        {where ? ` in ${where}` : ''}
      </h2>
      <p className="mt-1 text-gray-700">
        {showSearched
          ? `No mentions found in ${meetingsSearched!.toLocaleString()} meeting transcripts we searched.`
          : where
            ? `We don’t have every record for ${where} yet. Try a wider search.`
            : q
              ? 'Try fewer or different words.'
              : 'Try taking a filter off.'}
      </p>
      <div data-testid="search-empty-next">
        {(state || chips.length > 0) && (
          <div className="mt-4 flex flex-wrap gap-2">
            {state && (
              <button type="button" onClick={onNationwide} className={button}>
                {q ? `Search the whole country for “${q}”` : 'Search the whole country'}
              </button>
            )}
            {city && state && (
              <button type="button" onClick={onWholeState} className={button}>
                Search all of {stateName}
              </button>
            )}
            {chips.map((c) => (
              <button key={c.key} type="button" onClick={c.remove} className={button}>
                Remove {c.label}
              </button>
            ))}
            {chips.length > 1 && (
              <button type="button" onClick={onClearAll} className={button}>
                Clear all filters
              </button>
            )}
          </div>
        )}
        {others.length > 0 && (
          <>
            <h3 className={label}>Were you looking for a town?</h3>
            <ul className="mt-2 flex list-none flex-wrap gap-2 p-0">
              {others.map((t) => (
                <li key={t.url}>
                  <Link to={t.url!} className={chip}>{t.label}</Link>
                </li>
              ))}
            </ul>
          </>
        )}
        {(topics.data?.length ?? 0) > 0 && (
          <>
            <h3 className={label}>Read about a topic</h3>
            <ul className="mt-2 flex list-none flex-wrap gap-2 p-0">
              {topics.data!.filter((t) => t.query_id).map((t) => (
                <li key={t.topic_id}>
                  <Link to={`/stories/${encodeURIComponent(t.query_id!)}${state ? `?state=${state}` : ''}`} className={chip}>{t.name}</Link>
                </li>
              ))}
            </ul>
          </>
        )}
        <div className="mt-4 flex flex-wrap gap-x-6 gap-y-1">
          <button type="button" onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))} className={link}>
            Choose a town
          </button>
          {city && state && (
            <Link to={`/your-town?${place}`} className={link}>
              See what we have for {city}
            </Link>
          )}
          <Link to={place ? `/browse-topics?${place}` : '/browse-topics'} className={link}>
            Browse topics
          </Link>
          <Link to={place ? `/chat?${place}` : '/chat'} className={link}>
            Ask a question about meetings
          </Link>
        </div>
      </div>
    </section>
  )
}
