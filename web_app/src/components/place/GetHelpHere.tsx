import { lazy, Suspense, useState } from 'react'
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

import ForSomeoneElse from '../actions/ForSomeoneElse'
import { track, type ShareMethod } from '../../lib/analytics'
import { helpCallScript, helpText, helpVoiceScript, telHref } from '../../utils/actionScripts'

const HelpMap = lazy(() => import('./HelpMap'))

/** The conversions for a listing (#2305, #2323): a health center under Health care, otherwise a shelter or help line. */
function helpEvents(tag: HelpTag) {
  return tag === 'health_care'
    ? ({ call: 'call_health_center', share: 'share_health_center', content: 'health_center' } as const)
    : ({ call: 'contact_shelter', share: 'share_shelter', content: 'shelter' } as const)
}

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
  // A withheld row (a domestic violence shelter) shows its name, city and phone: never an address.
  const address = r.location_withheld ? null : [r.address, r.city, r.state_code, r.zip].filter(Boolean).join(', ')
  const tel = telHref(r.phone)
  const ev = helpEvents(tag)
  const [script, setScript] = useState(false)
  const sent = (method: ShareMethod) => {
    track(ev.share, { state_code: r.state_code ?? undefined, method, for_someone_else: true })
    if (method === 'text') track('send_text', { state_code: r.state_code ?? undefined, content_type: ev.content })
  }
  return (
    <li className="px-5 py-4" data-help-row={r.resource_id} data-withheld={r.location_withheld ? 'true' : undefined}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="font-semibold text-gray-900">{r.name}</span>
        {r.service_tags.includes(tag) && (
          <span className="rounded bg-gray-100 px-2 py-0.5 text-xs text-gray-700" data-help-match="">
            Matched: {helpTagLabel(tag)}
          </span>
        )}
      </div>
      <div className="mt-1 text-sm text-gray-700">
        {r.location_withheld ? r.city : address || r.city}
      </div>
      <div className="mt-1 flex flex-wrap gap-x-4 text-sm">
        {r.phone && tel && (
          <a href={tel} className="underline" onClick={() => track(ev.call, { state_code: r.state_code ?? undefined, method: 'tel' })}>
            {r.phone}
          </a>
        )}
        {site && (
          <a href={site} target="_blank" rel="noopener noreferrer" className="underline">
            Website
          </a>
        )}
      </div>
      <div className="mt-2 text-sm">
        <button type="button" className="underline" aria-expanded={script} onClick={() => setScript((v) => !v)}>
          Call script
        </button>
        {script && <p className="mt-1 max-w-prose text-gray-700" data-call-script="">{helpCallScript(r, tag)}</p>}
        <ForSomeoneElse text={helpText(r)} voiceScript={helpVoiceScript(r)} onSent={sent} />
      </div>
      <div className="mt-1 text-xs text-gray-500" data-help-credit="">
        {source ? (
          <a href={source} target="_blank" rel="noopener noreferrer" className="underline">
            {r.attribution}
          </a>
        ) : (
          r.attribution
        )}
      </div>
    </li>
  )
}

export interface GetHelpViewProps {
  placeName?: string | null
  tag: HelpTag
  onTag: (tag: HelpTag) => void
  data: HelpResources | undefined
  loading: boolean
  failed: boolean
}

/** The section without its data fetching: what the reader sees for one tag and one response. */
export function GetHelpView({ placeName, tag, onTag, data, loading, failed }: GetHelpViewProps) {
  const label = helpTagLabel(tag)
  const scope = `${label}${placeName ? ` · ${placeName}` : ''}`
  const items = data?.items ?? []
  const pins = items.filter(pinnable)
  return (
    <section className="mb-8" data-help-section="" data-help-tag={tag} aria-label="Get help here">
      <h2 className="mb-3 text-xl font-bold text-gray-900">Get help here · {scope}</h2>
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
  return <GetHelpView placeName={placeName} tag={tag} onTag={onTag} data={q.data} loading={q.isPending} failed={q.isError} />
}
