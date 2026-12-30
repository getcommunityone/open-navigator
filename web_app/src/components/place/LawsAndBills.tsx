// The laws and bills on a town's front page (owner, 2026-12-29, #5628): the place's own newest ordinances and resolutions, and
// the newest action on its state's bills. What each does and where it stands, never a side.
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchLegislation, type LegislationItem, type LegislationResponse } from '../../api/legislation'
import type { PlaceIdentity } from '../../api/places'
import { townPath } from '../../utils/townPaths'

const SHOWN = 3
const all = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 hover:underline'

function lawDate(iso: string | null): string | null {
  const d = iso ? new Date(`${iso.slice(0, 10)}T12:00:00Z`) : null
  return d && !Number.isNaN(d.getTime()) ? d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }) : null
}

function Rows({ items }: { items: readonly LegislationItem[] }) {
  return (
    <ul className="m-0 mt-2 list-none divide-y divide-gray-200 p-0">
      {items.map((i) => {
        const meta = [i.status ? i.status.charAt(0).toUpperCase() + i.status.slice(1) : null, lawDate(i.final_action_date ?? i.introduced_date)].filter(Boolean).join(' · ')
        const page = i.url && i.url.startsWith('/') ? i.url : null
        return (
          <li key={i.legislative_item_id} className="py-3">
            <p className="m-0 text-base font-bold leading-snug text-gray-900">
              {page ? <Link to={page} className="text-gray-900 no-underline hover:underline">{i.title}</Link> : i.title}
            </p>
            <p className="m-0 mt-0.5 text-sm text-gray-600">{[i.identifier, meta].filter(Boolean).join(' · ')}</p>
          </li>
        )
      })}
    </ul>
  )
}

export function LawsAndBillsView({ place, local, state }: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name' | 'state' | 'state_code'>
  local: LegislationResponse | undefined
  state: LegislationResponse | undefined
}) {
  const laws = local?.items.slice(0, SHOWN) ?? []
  const bills = state?.items.slice(0, SHOWN) ?? []
  if (laws.length === 0 && bills.length === 0) return null
  return (
    <section className="mt-8" aria-labelledby="laws-and-bills" data-testid="laws-and-bills">
      <h2 id="laws-and-bills" className="m-0 border-b-2 border-gray-900 pb-2 font-display text-2xl font-bold text-gray-900">Laws and bills</h2>
      <div className={`grid gap-x-8 ${laws.length && bills.length ? 'sm:grid-cols-2' : ''}`}>
        {laws.length > 0 && (
          <div className="min-w-0 pt-4" data-testid="front-local-laws">
            <h3 className="m-0 text-sm font-bold text-teal-800">{place.name}</h3>
            <Rows items={laws} />
            <Link to={`${townPath(place.jurisdiction_id, 'government')}#local-laws`} className={all}>
              {local!.total > laws.length ? `All ${local!.total.toLocaleString('en-US')} local laws on file` : 'Local laws on file'} →
            </Link>
          </div>
        )}
        {bills.length > 0 && (
          <div className="min-w-0 pt-4" data-testid="front-state-bills">
            <h3 className="m-0 text-sm font-bold text-teal-800">{place.state ?? place.state_code} bills</h3>
            <Rows items={bills} />
            <Link to={`/search?${new URLSearchParams({ tab: 'legislation', type: 'bill', state: place.state_code ?? '' })}`} className={all}>
              All {place.state ?? place.state_code} bills →
            </Link>
          </div>
        )}
      </div>
    </section>
  )
}

export default function LawsAndBills({ place }: { place: PlaceIdentity }) {
  const local = useQuery({
    queryKey: ['town', 'front-laws', place.jurisdiction_id],
    queryFn: () => fetchLegislation({ jurisdiction_id: place.jurisdiction_id, limit: SHOWN }),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const state = useQuery({
    queryKey: ['town', 'front-bills', place.state_code],
    queryFn: () => fetchLegislation({ type: 'bill', state: place.state_code!, limit: SHOWN }),
    enabled: Boolean(place.state_code),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  return <LawsAndBillsView place={place} local={local.data} state={state.data} />
}
