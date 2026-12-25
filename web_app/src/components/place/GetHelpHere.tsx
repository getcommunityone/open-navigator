import { lazy, Suspense, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { withSpan } from '../../instrumentation'
import {
  HELP_TAGS,
  type HelpResource,
  type HelpResources,
  type HelpTag,
  fetchHelpResources,
  helpTagLabel,
  parseHelpTag,
  pinnable,
  safeUrl,
} from '../../api/homelessResources'

import HelpActions from '../actions/HelpActions'
import { faithLabel, streetOnly } from '../../api/homelessResources'
import { track } from '../../lib/analytics'
import { asOfDate, helpEvents } from '../../utils/helpScripts'

import CareLinks from './CareLinks'
import { PLAIN_NAMES } from '../../utils/plainNames'

const HelpMap = lazy(() => import('./HelpMap'))

/**
 * "Get help here" on the place page (#2314): one list of local help listings (#2289), filtered by one tag at a time, the
 * same rows as one clustered map layer. The tag is in the URL (`?help=food_pantry`; absent means Shelter), so it
 * survives refresh and links. The title names the place and the tag in effect; each row says which tag it matched.
 * Nothing is invented: no rows is the 211 line, and an unavailable table is said to be unavailable.
 */

function Empty() {
  return (
    <p data-help-empty="">
      No listings found here. Call 211 or visit{' '}
      <a href="https://211.org" target="_blank" rel="noopener noreferrer" className="underline">
        211.org
      </a>
    </p>
  )
}

function Row({ r, tag }: { r: HelpResource; tag: HelpTag }) {
  const site = safeUrl(r.website_url)
  const source = safeUrl(r.source_url)
  // #2319: a neutral note on the organization (no colour, icon or ordering); nothing when unknown.
  const faith = faithLabel(r)
  // A withheld row (a domestic violence shelter) shows its name, city and phone: never an address.
  const address = r.location_withheld ? null : [streetOnly(r.address, r.where_inside), r.city, r.state_code, r.zip].filter(Boolean).join(', ')
  return (
    <li className="px-5 py-4" data-help-row={r.resource_id} data-withheld={r.location_withheld ? 'true' : undefined}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span>
          <span className="font-semibold text-gray-900">{r.name}</span>
          {faith && (
            <span className="ml-2 text-xs text-gray-600" data-help-faith="">
              {faith}
            </span>
          )}
        </span>
        {r.service_tags.includes(tag) && (
          <span className="rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-700" data-help-match="">
            Matched: {helpTagLabel(tag)}
          </span>
        )}
      </div>
      <div className="mt-1 text-sm text-gray-700">
        {r.location_withheld ? r.city : address || r.city}
      </div>
      {!r.location_withheld && r.where_inside && (
        <div className="mt-0.5 text-sm text-gray-900" data-help-inside="">
          Inside: <span className="font-semibold">{r.where_inside}</span>
        </div>
      )}
      <div className="mt-1 flex flex-wrap gap-x-4 text-sm">
        {r.phone && (
          <a href={`tel:${r.phone.replace(/[^+\d]/g, '')}`} className="underline" onClick={() => track(helpEvents(tag).call, { state_code: r.state_code ?? undefined, method: 'tel' })}>
            {r.phone}
          </a>
        )}
        {site && (
          <a href={site} target="_blank" rel="noopener noreferrer" className="underline">
            Website
          </a>
        )}
      </div>
      <HelpActions resource={r} tag={tag} />
      <div className="mt-1 text-xs text-gray-500" data-help-credit="">
        {source ? (
          <a href={source} target="_blank" rel="noopener noreferrer" className="underline">
            {r.attribution}
          </a>
        ) : (
          r.attribution
        )}
        {asOfDate(r.as_of) && <span data-help-as-of="">, as of {asOfDate(r.as_of)}</span>}
        {/* #2306: hours and openings change; we never claim a visit is booked. */}
        {tag === 'health_care' && r.service_tags.includes('health_care') && <span>. Call to confirm hours.</span>}
      </div>
    </li>
  )
}

export interface GetHelpViewProps {
  placeName?: string | null
  tag: HelpTag
  /** Absent on a page about one kind of help: no buttons then (#5262). */
  onTag?: (tag: HelpTag) => void
  data: HelpResources | undefined
  loading: boolean
  failed: boolean
  /** Shown above the listings for this tag: on Health care, where to check a wait or book a visit (#2897). */
  children?: ReactNode
}

/** The section without its data fetching: what the reader sees for one tag and one response. */
export function GetHelpView({ placeName, tag, onTag, data, loading, failed, children }: GetHelpViewProps) {
  const label = helpTagLabel(tag)
  const scope = `${label}${placeName ? ` · ${placeName}` : ''}`
  const items = data?.items ?? []
  const pins = items.filter(pinnable)
  return (
    <section className="mb-8" data-help-section="" data-help-tag={tag} aria-label={PLAIN_NAMES.help}>
      <h2 className="mb-3 text-xl font-bold text-gray-900">{PLAIN_NAMES.help} · {scope}</h2>
      {onTag && (
      <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Kind of help">
        {HELP_TAGS.map((t) => (
          <button
            key={t.tag}
            type="button"
            aria-pressed={t.tag === tag}
            onClick={() => onTag(t.tag)}
            className={`rounded-full border px-3 py-1 text-sm ${t.tag === tag ? 'border-[#1d6b5f] bg-[#1d6b5f] text-white' : 'border-gray-300 bg-white text-gray-700'}`}
          >
            {t.label}
          </button>
        ))}
      </div>
      )}
      {children}
      <div className="rounded-lg border border-gray-200 bg-white p-4">
        {loading ? (
          <p role="status">Loading help listings…</p>
        ) : failed ? (
          <p role="alert">Help listings could not be loaded right now.</p>
        ) : !data?.available ? (
          <p data-help-unavailable="">Help listings are not available yet.</p>
        ) : items.length === 0 ? (
          <Empty />
        ) : (
          <>
            {pins.length > 0 && (
              <div className="mb-4" data-help-pins={pins.length}>
                <Suspense fallback={<div role="status">Loading the map…</div>}>
                  <HelpMap items={items} scopeLabel={scope} />
                </Suspense>
              </div>
            )}
            {data.total > items.length && (
              <p className="mb-2 text-sm text-gray-600" data-help-count="">
                Showing {items.length.toLocaleString()} of {data.total.toLocaleString()}
              </p>
            )}
            <ul className="divide-y divide-gray-100">
              {items.map((r) => (
                <Row key={r.resource_id} r={r} tag={tag} />
              ))}
            </ul>
          </>
        )}
      </div>
    </section>
  )
}

export default function GetHelpHere({ jurisdictionId, placeName }: { jurisdictionId: string; placeName?: string | null }) {
  const [params, setParams] = useSearchParams()
  const tag = parseHelpTag(params.get('help'))
  const q = useQuery({
    queryKey: ['homeless-resources', jurisdictionId, tag],
    queryFn: () => withSpan('help_resources.load', () => fetchHelpResources(jurisdictionId, tag), { 'help.tag': tag }),
    enabled: Boolean(jurisdictionId),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const onTag = (next: HelpTag) =>
    setParams(
      (prev) => {
        const p = new URLSearchParams(prev)
        p.set('help', next)
        return p
      },
      { replace: true },
    )
  return (
    <GetHelpView placeName={placeName} tag={tag} onTag={onTag} data={q.data} loading={q.isPending} failed={q.isError}>
      {tag === 'health_care' && <CareLinks jurisdictionId={jurisdictionId} placeName={placeName} />}
    </GetHelpView>
  )
}
