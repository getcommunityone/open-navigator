import { Link } from 'react-router-dom'
import type { FilterChip } from '../../utils/searchUrl'
import { expandStateName } from '../../utils/formatters'

/**
 * A search that found nothing (#4267): what was searched for and where, then ways on. A wider place comes first, because a
 * town we hold few records for is the usual reason.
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
  const button =
    'inline-flex min-h-[44px] items-center rounded-lg border border-teal-700 px-4 py-2 text-left text-sm font-semibold text-teal-800 hover:bg-teal-50'
  const link = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline underline-offset-4'
  return (
    <section
      className="rounded-lg border border-gray-200 bg-white p-6"
      aria-labelledby="nothing-found-h"
      data-testid="nothing-found"
    >
      <h2 id="nothing-found-h" className="text-xl font-semibold text-gray-900">
        Nothing found{q ? ` for “${q}”` : ''}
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
      {(state || chips.length > 0) && (
        <div className="mt-4 flex flex-wrap gap-2">
          {city && state && (
            <button type="button" onClick={onWholeState} className={button}>
              Search all of {stateName}
            </button>
          )}
          {state && (
            <button type="button" onClick={onNationwide} className={button}>
              Search the whole country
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
      <div className="mt-3 flex flex-wrap gap-x-6 gap-y-1">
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
    </section>
  )
}
