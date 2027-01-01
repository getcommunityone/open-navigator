// "Why requests get approved or denied" on a town's Meetings page (#6019): the arguments on record when land-use requests
// were denied, and how often the same ones came up in requests that were approved anyway. A place we don't cover yet, or
// with too few decisions, shows nothing. No one is named.
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchRequestArguments, type RequestArgument, type RequestArgumentsResponse } from '../../api/requestArguments'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import HowCalculated from '../stance/HowCalculated'
import { formatDecisionDate } from './PlaceDecisionsList'

const SHOWN = 5

const TYPE_NAMES: Record<string, string> = {
  rezoning: 'Rezonings and annexations',
  variance: 'Variances (exceptions to a zoning rule)',
  short_term_rental: 'Short-term rentals',
  special_exception: 'Special exceptions and conditional uses',
  subdivision: 'Subdivisions and planned developments',
  historic_district: 'Historic district changes',
}

export const HOW_COUNTED =
  'We read the decisions in recorded meetings that the record shows were discussed, so routine approvals may be missing. ' +
  'An argument is counted when its words are in our AI summary of the reasons against a request, and one request can have several. ' +
  'A planning commission’s recommendation and the council’s later vote count as two decisions. ' +
  'The counts show what was said, not what caused the result.'

function Argument({ item, data }: { item: RequestArgument; data: RequestArgumentsResponse }) {
  return (
    <li className="px-4 py-3" data-testid="request-argument">
      <h3 className="m-0 text-base font-bold text-gray-900">{item.label}</h3>
      <p className="m-0 mt-0.5 text-sm text-gray-700">
        In {item.denied} of {data.denied} denials · in {item.approved} of {data.approved_with_objection} approvals with an objection
      </p>
      {(item.examples ?? []).length > 0 && (
        <details className="mt-1">
          <summary className="inline-flex min-h-[44px] cursor-pointer items-center text-sm font-semibold text-teal-800">See examples</summary>
          <ul className="m-0 list-none space-y-2 p-0 pb-1">
            {(item.examples ?? []).map((e) => (
              <li key={e.url} className="text-sm">
                <span className="text-gray-600">{e.outcome === 'denied' ? 'Denied' : 'Approved'} · {formatDecisionDate(e.meeting_date)}</span>
                <br />
                <Link to={e.url} className="font-medium text-gray-900 hover:underline">{e.headline}</Link>
              </li>
            ))}
          </ul>
        </details>
      )}
    </li>
  )
}

/** The drawing, apart from its request, so it is tested without one. */
export function RequestArgumentsView({ placeName, data }: { placeName: string; data: RequestArgumentsResponse | undefined }) {
  const all = data?.arguments ?? []
  const shown = all.slice(0, SHOWN)
  const more = all.slice(SHOWN)
  if (!data?.available || shown.length === 0) return null
  const approved = data.approved ?? 0
  const objected = data.approved_with_objection ?? 0
  return (
    <section className="mt-10" aria-labelledby="request-arguments-h" data-testid="request-arguments">
      <h2 id="request-arguments-h" className="m-0 text-2xl font-bold text-gray-900">
        Why requests get approved or denied in {placeName} <HowCalculated caption={{ basis: HOW_COUNTED }} />
      </h2>
      <p className="m-0 mt-1 text-gray-700">
        We read {approved + (data.denied ?? 0)} zoning and land-use decisions from {formatDecisionDate(data.first_date)} to {formatDecisionDate(data.last_date)}:{' '}
        {approved} approved and {data.denied} denied. {approved - objected} of the approvals have no objection on record.
      </p>
      <p className="m-0 mt-1 text-sm text-gray-600">{NEUTRAL_LINE}</p>
      <ul className="m-0 mt-3 list-none divide-y divide-gray-200 rounded-lg border border-gray-200 bg-white p-0">
        {shown.map((a) => <Argument key={a.argument_slug} item={a} data={data} />)}
      </ul>
      {more.length > 0 && (
        <details className="mt-3" data-testid="more-arguments">
          <summary className="inline-flex min-h-[44px] cursor-pointer items-center font-semibold text-teal-800">
            Show {more.length} more {more.length === 1 ? 'argument' : 'arguments'}
          </summary>
          <ul className="m-0 list-none divide-y divide-gray-200 rounded-lg border border-gray-200 bg-white p-0">
            {more.map((a) => <Argument key={a.argument_slug} item={a} data={data} />)}
          </ul>
        </details>
      )}
      <details className="mt-3">
        <summary className="inline-flex min-h-[44px] cursor-pointer items-center font-semibold text-teal-800">Results by type of request</summary>
        <ul className="m-0 list-none space-y-1 p-0 text-sm text-gray-800" data-testid="request-types">
          {(data.request_types ?? []).map((t) => (
            <li key={t.request_type}>{TYPE_NAMES[t.request_type] ?? 'Other requests'}: {t.approved} approved, {t.denied} denied</li>
          ))}
        </ul>
      </details>
    </section>
  )
}

export default function RequestArguments({ jurisdictionId, placeName }: { jurisdictionId: string; placeName: string }) {
  const { data } = useQuery({
    queryKey: ['request-arguments', jurisdictionId],
    queryFn: () => fetchRequestArguments(jurisdictionId),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  return <RequestArgumentsView placeName={placeName} data={data} />
}
