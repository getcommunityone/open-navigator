// The public schools a search names, over the results (#5832). A school has no page of its own here: its card opens the page of
// the district that runs it, where the school board's meetings are, and says so. No principal, teacher or student is shown.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { useSavedLocation } from '../../contexts/LocationContext'
import { expandStateName } from '../../utils/formatters'
import { fetchSchools, mayNameSchool, schoolLine, SCHOOLS_MORE, SCHOOLS_OFFERED } from '../../utils/schoolLookup'
import { townPath } from '../../utils/townPaths'

/** `state` and `city`: the place the search is held to. The list is held to the state; the city's own schools come first. */
export default function SchoolsNamed({ q, state, city }: { q: string; state?: string; city?: string }) {
  const reader = useSavedLocation()
  const [openedFor, setOpenedFor] = useState('')
  const asked = `${q.trim().toLowerCase()}|${state ?? ''}`
  const limit = openedFor === asked ? SCHOOLS_MORE : SCHOOLS_OFFERED
  const nearState = state || reader?.state
  const nearCity = city || (nearState === reader?.state ? reader?.city : undefined)
  const { data } = useQuery({
    queryKey: ['search-schools', asked, nearState ?? '', nearCity ?? '', limit],
    queryFn: () => fetchSchools({ q, state, nearState, nearCity, limit }),
    enabled: mayNameSchool(q),
    staleTime: 5 * 60_000,
    // Only the same search's shorter list stays while the longer one loads.
    placeholderData: (previous, query) => (query?.queryKey[1] === asked ? previous : undefined),
  })
  if (!data || data.items.length === 0) return null
  const more = data.total - data.items.length
  const where = data.state_code ? `in ${expandStateName(data.state_code)}` : 'across the country'
  return (
    <section aria-labelledby="schools-named-h" className="mb-4 rounded-2xl border border-teal-200 bg-[#ecfdf5] p-4 sm:p-5" data-testid="schools-named">
      <h2 id="schools-named-h" className="text-lg font-bold text-gray-900">
        {data.total.toLocaleString()} public {data.total === 1 ? 'school matches' : 'schools match'} this name {where}
      </h2>
      <ul className="mt-2 grid list-none gap-2 p-0 sm:grid-cols-2 lg:grid-cols-3">
        {data.items.map((s) => {
          const words = (
            <>
              <span className="block font-semibold text-gray-900">{s.name}</span>
              <span className="block text-sm text-gray-700">{schoolLine(s)}</span>
              {s.run_by && <span className="block text-sm text-gray-700">Run by {s.run_by}</span>}
            </>
          )
          const card = 'block h-full rounded-lg border bg-white px-4 py-3'
          return (
            <li key={s.ncessch}>
              {s.school_district_jurisdiction_id ? (
                <Link to={townPath(s.school_district_jurisdiction_id)} className={`${card} border-teal-700 hover:bg-teal-50`}>
                  {words}
                  <span className="mt-1 block text-sm font-semibold text-teal-800 underline underline-offset-4">Open the school district’s page</span>
                </Link>
              ) : (
                <div className={`${card} border-stone-300`}>
                  {words}
                  <span className="mt-1 block text-sm text-gray-700">We don’t have a page for who runs this school.</span>
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {more > 0 && (
        <p className="mt-2 text-gray-700">
          {limit === SCHOOLS_OFFERED ? (
            <button type="button" onClick={() => setOpenedFor(asked)} className="min-h-[44px] font-semibold text-teal-800 underline underline-offset-4">
              Show more ({more.toLocaleString()} not shown)
            </button>
          ) : (
            `${more.toLocaleString()} more not shown. ${data.state_code ? 'Type more of the name to find one.' : 'Add a state to the name to find one.'}`
          )}
        </p>
      )}
    </section>
  )
}
