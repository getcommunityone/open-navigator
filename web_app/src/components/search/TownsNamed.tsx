// The towns whose name is what was searched for, over the results of a search held to one place (#5806): a reader in
// Tuscaloosa who types "Stockbridge" is offered Stockbridge's page before "Nothing found".
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { MapPinIcon } from '@heroicons/react/24/outline'
import { townsKey } from '../../hooks/useSearchSuggestions'
import { COMMUNITY, fetchTowns, mayNameTown, townsNamed } from '../../utils/townSuggestions'

/**
 * `state`: the reader's own (its code), whose towns come first (#5825). With none, the search is of the whole country and its
 * results already list the towns, so only a community that has no government of its own is added here.
 */
export default function TownsNamed({ q, state }: { q: string; state?: string | null }) {
  const towns = useQuery({
    queryKey: townsKey(q),
    queryFn: () => fetchTowns(q),
    enabled: !q.includes('"') && mayNameTown(q),
    staleTime: 5 * 60_000,
  })
  const own = (label: string) => (state && label.endsWith(`, ${state.toUpperCase()}`) ? 0 : 1)
  const named = townsNamed(q, towns.data ?? []).filter((t) => state || t.kind === COMMUNITY).sort((a, b) => own(a.label) - own(b.label))
  if (named.length === 0) return null
  return (
    <nav aria-label="Towns with this name" className="mb-4 rounded-2xl border border-teal-200 bg-[#ecfdf5] p-4 sm:p-5" data-testid="towns-named">
      <h2 className="text-lg font-bold text-gray-900">{named.length > 1 ? 'Which place?' : named[0].kind === COMMUNITY ? 'Open the local government’s page' : 'Open the town’s page'}</h2>
      <ul className="mt-2 flex list-none flex-wrap gap-2 p-0">
        {named.map((t) => (
          <li key={t.url}>
            <Link to={t.url!} title={t.detail} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-teal-700 bg-white px-4 py-1.5 text-[15px] font-semibold text-teal-800 hover:bg-teal-50">
              <MapPinIcon className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>
                {t.label}
                {/* It opens another government's page, so it says whose before the reader presses it. */}
                {t.kind === COMMUNITY && <span className="block text-sm font-normal text-gray-700">{t.detail}</span>}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
