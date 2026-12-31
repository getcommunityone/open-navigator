// The towns whose name is what was searched for, over the results of a search held to one place (#5806): a reader in
// Tuscaloosa who types "Stockbridge" is offered Stockbridge's page before "Nothing found".
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { MapPinIcon } from '@heroicons/react/24/outline'
import { townsKey } from '../../hooks/useSearchSuggestions'
import { COMMUNITY, fetchTowns, mayNameTown, townsNamed } from '../../utils/townSuggestions'

/** `state`: the reader's own (its code), whose towns come first (#5825). */
export default function TownsNamed({ q, state }: { q: string; state?: string | null }) {
  const towns = useQuery({
    queryKey: townsKey(q),
    queryFn: () => fetchTowns(q),
    enabled: !q.includes('"') && mayNameTown(q),
    staleTime: 5 * 60_000,
  })
  const own = (label: string) => (state && label.endsWith(`, ${state.toUpperCase()}`) ? 0 : 1)
  const named = [...townsNamed(q, towns.data ?? [])].sort((a, b) => own(a.label) - own(b.label))
  if (named.length === 0) return null
  return (
    <nav aria-label="Towns with this name" className="mb-4 rounded-2xl border border-teal-200 bg-[#ecfdf5] p-4 sm:p-5" data-testid="towns-named">
      <h2 className="text-lg font-bold text-gray-900">{named.length === 1 ? 'Open the town’s page' : 'Which town?'}</h2>
      <ul className="mt-2 flex list-none flex-wrap gap-2 p-0">
        {named.map((t) => (
          <li key={t.url}>
            <Link to={t.url!} title={t.detail} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-teal-700 bg-white px-4 text-[15px] font-semibold text-teal-800 hover:bg-teal-50">
              <MapPinIcon className="h-4 w-4" aria-hidden="true" />{t.label}
              {/* It opens another government's page, so it says whose before the reader presses it. */}
              {t.kind === COMMUNITY && <span className="text-sm font-normal text-gray-700">{t.detail?.replace(/^Community/, 'community')}</span>}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
