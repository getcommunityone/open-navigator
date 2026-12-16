import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import LoadError from '../components/loading/LoadError'
import PageSkeleton from '../components/loading/PageSkeleton'
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { formatDay, groupMembers } from '../lib/governingBodies'
import {
  NOT_OFFICIAL,
  fromGovernmentHeading,
  governedLine,
  ineligibleLine,
  placeName,
  primaryBody,
  type CommunitySite as Site,
} from '../lib/communitySites'

/** The meetings page link a place takes: the Census geoid at the end of the jurisdiction_id, as the place pages use. */
function placeMeetingsPath(jurisdictionId: string): string {
  const geoid = jurisdictionId.match(/_(\d+)$/)?.[1] ?? jurisdictionId
  return `/jurisdiction/${encodeURIComponent(geoid)}/meetings`
}

const box = 'mt-3 rounded-lg border border-gray-200 bg-white p-4 text-sm text-gray-600'

/** What the page shows when the place's page was taken down (the API answers 410, #3912). */
export interface TakenDown {
  taken_down: true
  message: string
}

export const TAKEN_DOWN_FALLBACK = 'This community page was taken down at a request.'

/**
 * A 410 from GET /api/community-sites/{id} means the page was taken down: the answer carries only
 * `{detail: {hidden: true, message}}`, never page content. Anything else is not a takedown (null).
 */
export function takenDownFromError(err: unknown): TakenDown | null {
  const res = (err as { response?: { status?: number; data?: { detail?: { hidden?: boolean; message?: unknown } } } })
    ?.response
  if (res?.status !== 410) return null
  const message = res.data?.detail?.message
  return { taken_down: true, message: typeof message === 'string' && message.trim() ? message : TAKEN_DOWN_FALLBACK }
}

/** The plain taken-down state: no place name, no page content, only the message and a way on. */
export function CommunitySiteTakenDownView({ data }: { data: TakenDown }) {
  return (
    <div data-testid="community-taken-down">
      <h1 className="text-2xl font-bold text-gray-900">Page taken down</h1>
      <p className={box}>{data.message}</p>
      <p className="mt-3 text-sm">
        <Link to="/" className="underline">
          Go to the CommunityOne home page
        </Link>
      </p>
    </div>
  )
}

/** The page body for one place (pure, so tests render it without the network). */
export function CommunitySiteView({ data }: { data: Site }) {
  const { place, governing } = data
  if (!data.eligible) {
    return (
      <div data-testid="community-ineligible">
        <h1 className="text-2xl font-bold text-gray-900">{placeName(place)}</h1>
        <p className={box}>{ineligibleLine(data)}</p>
        {data.ineligible_reason === 'has_website' && place.website_url ? (
          <p className="mt-3 text-sm">
            <a href={place.website_url} rel="noopener noreferrer" target="_blank" className="underline">
              Visit {place.display_name}'s website
            </a>
          </p>
        ) : null}
      </div>
    )
  }

  const body = primaryBody(data.bodies)
  const seats = groupMembers(body?.members ?? []).filter((s) => s.is_current)
  const govLabel = governing ? governing.name : null

  return (
    <article>
      <div role="note" data-testid="not-official-banner" className="mb-6 rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
        <p className="font-semibold">{NOT_OFFICIAL}</p>
        <p className="mt-1">
          {governedLine(data)}{' '}
          {governing ? (
            governing.website_url ? (
              <a href={governing.website_url} rel="noopener noreferrer" target="_blank" className="underline">
                {governing.name}'s official website
              </a>
            ) : (
              <Link to={placeMeetingsPath(governing.jurisdiction_id)} className="underline">
                {governing.name} on CommunityOne
              </Link>
            )
          ) : null}
        </p>
      </div>

      <header className="mb-6">
        <h1 className="text-2xl font-bold text-gray-900 sm:text-3xl">{placeName(place)}</h1>
        <p className="mt-1 text-sm text-gray-600">A CommunityOne page about {place.display_name}</p>
      </header>

      {data.from_government ? (
        // #3912: the government's own words, apart from the record and labelled as theirs; it never replaces a section.
        <section aria-labelledby="from-government-heading" data-testid="from-government" className="mb-8 rounded-lg border border-blue-200 bg-blue-50 p-4">
          <h2 id="from-government-heading" className="text-lg font-semibold text-gray-900">
            {fromGovernmentHeading(data.from_government)}
          </h2>
          <p className="mt-1 text-xs text-gray-600">Written by {data.from_government.government_name}, not by CommunityOne.</p>
          {data.from_government.description ? (
            <p className="mt-2 whitespace-pre-line text-sm text-gray-800">{data.from_government.description}</p>
          ) : null}
          {data.from_government.links.length > 0 ? (
            <ul className="mt-2 list-disc pl-5 text-sm">
              {data.from_government.links.map((l, i) => (
                <li key={`${i}-${l.url}`}>
                  <a href={l.url} rel="noopener noreferrer nofollow" target="_blank" className="underline">
                    {l.label}
                  </a>
                </li>
              ))}
            </ul>
          ) : null}
        </section>
      ) : null}

      <section aria-labelledby="represents-heading" className="mb-8">
        <h2 id="represents-heading" className="text-xl font-bold text-gray-900">
          Who represents you
        </h2>
        {body && seats.length > 0 ? (
          <>
            <p className="mt-1 text-sm text-gray-600">
              <Link to={`/bodies/${encodeURIComponent(body.governing_body_id)}`} className="underline">
                {body.body_name}
              </Link>
              {govLabel ? `, ${govLabel}` : ''}
            </p>
            <ul className="mt-3 divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white" data-testid="members">
              {seats.map((s) => (
                <li key={s.key} className="px-4 py-3">
                  <p className="font-medium text-gray-900">{s.member_name}</p>
                  <p className="text-sm text-gray-600">{s.lines.join('; ')}</p>
                </li>
              ))}
            </ul>
          </>
        ) : (
          <p className={box} data-testid="members-empty">
            No official on record.{govLabel ? ` Contact ${govLabel}.` : ''}
          </p>
        )}
      </section>

      <section aria-labelledby="meetings-heading" className="mb-8">
        <h2 id="meetings-heading" className="text-xl font-bold text-gray-900">
          Recent meetings
        </h2>
        {data.recent_meetings.length > 0 ? (
          <ul className="mt-3 divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white" data-testid="meetings">
            {data.recent_meetings.map((m) => {
              const title = m.meeting_title || `${m.body_name} meeting`
              return (
                <li key={m.meeting_body_id} className="px-4 py-3 text-sm">
                  <p className="font-medium text-gray-900">
                    {m.event_meeting_id ? (
                      <Link to={`/meetings/${m.event_meeting_id}`} className="hover:underline">
                        {title}
                      </Link>
                    ) : (
                      title
                    )}
                  </p>
                  <p className="text-gray-600">
                    {m.body_name} · {formatDay(m.meeting_date)}
                    {m.video_url ? (
                      <>
                        {' · '}
                        <a href={m.video_url} rel="noopener noreferrer" target="_blank" className="underline">
                          Watch
                        </a>
                      </>
                    ) : null}
                  </p>
                </li>
              )
            })}
          </ul>
        ) : (
          <p className={box} data-testid="meetings-empty">
            No meetings on record yet.
          </p>
        )}
      </section>

      <footer className="border-t border-gray-200 pt-4 text-xs text-gray-500" data-testid="sources">
        <p className="font-semibold">Sources</p>
        <ul className="mt-1 space-y-0.5">
          {data.sources.map((s) => (
            <li key={s.section}>
              {s.section}: {s.tables.join(', ')}
              {s.updated_at ? ` (updated ${formatDay(s.updated_at)})` : ''}
            </li>
          ))}
        </ul>
        <p className="mt-2">{NOT_OFFICIAL} It is made by CommunityOne from public records.</p>
      </footer>
    </article>
  )
}

/**
 * A free hosted page for a place with no website of its own (#2754). Route: /community/:jurisdictionId. Every
 * section comes from GET /api/community-sites/{id}; an empty section says so.
 */
export default function CommunitySite() {
  const { jurisdictionId = '' } = useParams<{ jurisdictionId: string }>()
  const { data, isLoading, isError, refetch } = useQuery<Site | TakenDown>({
    queryKey: ['community-site', jurisdictionId],
    queryFn: () =>
      withSpan(
        'community_site.load',
        async () => {
          try {
            return (await api.get<Site>(`/community-sites/${encodeURIComponent(jurisdictionId)}`)).data
          } catch (err) {
            // A taken-down page is an answer, not a failure: show it at once, without a retry.
            const takenDown = takenDownFromError(err)
            if (takenDown) return takenDown
            throw err
          }
        },
        { 'jurisdiction.id': jurisdictionId },
      ),
    enabled: Boolean(jurisdictionId),
  })
  const takenDown = data && 'taken_down' in data ? data : null
  const site = data && !('taken_down' in data) ? data : null
  useDocumentTitle(
    site ? `${placeName(site.place)} — a CommunityOne page` : takenDown ? 'Page taken down' : 'Community page',
  )

  return (
    <div className="min-h-screen page-bg">
      <div className="mx-auto max-w-3xl px-4 pb-10 sm:px-6">
        {isLoading && <PageSkeleton what="this community’s page" />}
        {isError && <LoadError what="this page" onRetry={() => void refetch()} />}
        {takenDown && <CommunitySiteTakenDownView data={takenDown} />}
        {site && <CommunitySiteView data={site} />}
      </div>
    </div>
  )
}
