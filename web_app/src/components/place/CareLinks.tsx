import { useQuery } from '@tanstack/react-query'
import { withSpan } from '../../instrumentation'
import {
  type CareLinksResponse,
  EMERGENCY_NOTICE,
  NOT_MEDICAL_ADVICE,
  careHref,
  fetchCareLinks,
} from '../../api/careLinks'
import { asOfDate } from '../../utils/helpScripts'

/**
 * "Check a wait or book a visit" on the place page's Health care help tab (#2897, phase 1): for each hospital ER, urgent
 * care or clinic we hold hand-checked links for, the ways it publishes to check a wait or book a visit, each with the date
 * it was last checked. Links only, never a live wait number.
 *
 * The 911 notice comes first, always: while loading, when the table isn't published, when the request fails. Nothing
 * about the reader is sent beyond the place (no portal login, no health detail; AGENTS.md, "Privacy and data ethics").
 * With no links for the place, the section says so and points to the phone, never a made-up link.
 */

export interface CareLinksViewProps {
  placeName?: string | null
  data: CareLinksResponse | undefined
  loading: boolean
  failed: boolean
}

export function CareLinksView({ placeName, data, loading, failed }: CareLinksViewProps) {
  const notice = data?.emergency_notice || EMERGENCY_NOTICE
  const advice = data?.not_medical_advice || NOT_MEDICAL_ADVICE
  const facilities = data?.facilities ?? []
  return (
    <div className="mb-4 rounded-lg border border-gray-200 bg-white p-4" data-care-links="" aria-label="Check a wait or book a visit">
      <p className="mb-2 font-semibold text-red-800" role="note" data-care-notice="">
        {notice}
      </p>
      <h3 className="mb-1 text-lg font-semibold text-gray-900">
        Check a wait or book a visit{placeName ? ` · ${placeName}` : ''}
      </h3>
      <p className="mb-3 text-sm text-gray-600" data-care-advice="">
        {advice}
      </p>
      {loading ? (
        <p role="status">Loading care links…</p>
      ) : failed ? (
        <p role="alert">Care links could not be loaded right now. Call the clinic or hospital to ask about waits.</p>
      ) : !data?.available ? (
        <p data-care-unavailable="">Wait and booking links for this place are not available yet. Call the clinic or hospital to ask.</p>
      ) : facilities.length === 0 ? (
        <p data-care-empty="">We have no wait or booking links for this place yet. Call the clinic or hospital to ask.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {facilities.map((f) => (
            <li key={`${f.facility_name}|${f.ccn ?? ''}`} className="py-3" data-care-facility={f.facility_name}>
              <div className="font-semibold text-gray-900">{f.facility_name}</div>
              {f.fallback && (
                <p className="mt-1 text-sm text-gray-700" data-care-fallback="">
                  {f.fallback}
                </p>
              )}
              <ul className="mt-1 space-y-1 text-sm">
                {f.links.map((l) => {
                  const href = careHref(l)
                  if (!href) return null
                  const checked = asOfDate(l.checked_on)
                  const external = l.link_kind !== 'phone'
                  return (
                    <li key={l.link_kind} data-care-link={l.link_kind}>
                      <a
                        href={href}
                        className="underline"
                        {...(external ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
                      >
                        {l.label}
                      </a>
                      {l.link_kind === 'phone' && <span>: {l.url_or_phone}</span>}
                      {l.publisher === 'third_party' && <span className="text-gray-600"> (other estimates)</span>}
                      {checked && (
                        <span className="text-xs text-gray-500" data-care-checked="">
                          {' '}
                          · checked {checked}
                        </span>
                      )}
                    </li>
                  )
                })}
              </ul>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export default function CareLinks({ jurisdictionId, placeName }: { jurisdictionId: string; placeName?: string | null }) {
  const q = useQuery({
    queryKey: ['care-links', jurisdictionId],
    queryFn: () => withSpan('care_links.load', () => fetchCareLinks(jurisdictionId)),
    enabled: Boolean(jurisdictionId),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  return <CareLinksView placeName={placeName} data={q.data} loading={q.isPending} failed={q.isError} />
}
