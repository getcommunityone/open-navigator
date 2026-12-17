import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { withSpan } from '../../instrumentation'
import { fetchWorshipPlaces, worshipPlaces, type HelpResources } from '../../api/homelessResources'
import { NEUTRAL_LINE } from '../../utils/neutralLine'

/** How many places show before "Show all". */
const FIRST = 10

/**
 * Places of worship on a town's Community page (#4319): the help each one gives, from the same listings as Find local
 * help. A to Z, every faith alike, with no faith named, no services listed and no way to give (AGENTS.md, "Nonprofit
 * and neutral"). Left out when the town has none on record or the listings aren't available.
 */
export function PlacesOfWorshipView({ placeName, data }: { placeName: string; data: HelpResources | undefined }) {
  const [all, setAll] = useState(false)
  const places = data?.available ? worshipPlaces(data.items) : []
  if (!data || places.length === 0) return null
  const shown = all ? places : places.slice(0, FIRST)
  return (
    <section className="mb-8" data-worship-section="" aria-labelledby="worship-heading">
      <h2 id="worship-heading" className="mb-1 text-xl font-bold text-gray-900">
        Places of worship · {placeName}
      </h2>
      <p className="mb-1 text-sm text-gray-700">Food, shelter and other help they list for the public, A to Z. Call first: hours change.</p>
      <p className="mb-3 text-sm text-gray-700" data-neutral-line="">{NEUTRAL_LINE}</p>
      <div className="rounded-lg border border-gray-200 bg-white p-4">
        {data.total > data.items.length && (
          <p className="mb-2 text-sm text-gray-600">
            From the first {data.items.length.toLocaleString()} of {data.total.toLocaleString()} listings.
          </p>
        )}
        <ul className="divide-y divide-gray-100">
          {shown.map((p) => (
            <li key={p.key} className="py-3" data-worship-row="">
              <div className="font-semibold text-gray-900">{p.name}</div>
              <div className="text-sm text-gray-700">{[p.help.join(', '), [p.address, p.city].filter(Boolean).join(', ')].filter(Boolean).join(' · ')}</div>
              <div className="flex flex-wrap gap-x-4 text-sm">
                {p.phone && (
                  <a href={`tel:${p.phone.replace(/[^+\d]/g, '')}`} className="underline">
                    {p.phone}
                  </a>
                )}
                {p.website && (
                  <a href={p.website} target="_blank" rel="noopener noreferrer" className="underline">
                    Website
                  </a>
                )}
              </div>
              <div className="mt-1 text-xs text-gray-500">
                {p.sources.map((s, i) => (
                  <span key={s.attribution}>
                    {i > 0 && '; '}
                    {s.url ? (
                      <a href={s.url} target="_blank" rel="noopener noreferrer" className="underline">
                        {s.attribution}
                      </a>
                    ) : (
                      s.attribution
                    )}
                  </span>
                ))}
              </div>
            </li>
          ))}
        </ul>
        {places.length > FIRST && !all && (
          <button type="button" className="mt-2 min-h-[44px] text-sm font-semibold text-teal-800 underline" onClick={() => setAll(true)}>
            Show all {places.length.toLocaleString()}
          </button>
        )}
      </div>
    </section>
  )
}

export default function PlacesOfWorship({ jurisdictionId, placeName }: { jurisdictionId: string; placeName: string }) {
  const q = useQuery({
    queryKey: ['places-of-worship', jurisdictionId],
    queryFn: () => withSpan('places_of_worship.load', () => fetchWorshipPlaces(jurisdictionId)),
    enabled: Boolean(jurisdictionId),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  return <PlacesOfWorshipView placeName={placeName} data={q.data} />
}
