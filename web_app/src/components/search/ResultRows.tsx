// One result per line, for the All view and for the Towns and Topics lists (#5568): what it is, where and when, and why it
// matched. The title opens our own page; an outside site is its own link that says so (#4912).
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ChatBubbleLeftRightIcon, MapPinIcon } from '@heroicons/react/24/outline'
import { formatDateOnly } from '../../lib/dates'
import { highlightSnippet } from '../../lib/highlight'
import { holdsWords, markWords } from '../../lib/markWords'
import { internalMeetingUrl } from '../../lib/meetingHref'
import { inferThumbnailKind } from '../../lib/youtubeThumbnail'
import { outcomeLabel } from '../../utils/decisionOutcome'
import { isWebUrl } from '../../utils/localEvents'
import { townPath } from '../../utils/townPaths'
import { namesAPlace } from '../../utils/resultGroups'
import { placeLine } from '../../utils/townSuggestions'
import FollowTargetButton from '../FollowTargetButton'
import { useReaderFollows } from '../feed/useReaderFollows'
import MeetingThumbnail from '../MeetingThumbnail'

export interface RowResult {
  title: string
  subtitle?: string | null
  description?: string | null
  url?: string | null
  // eslint-disable-next-line @typescript-eslint/no-explicit-any -- each kind of result has its own fields
  metadata?: Record<string, any> | null
}

export interface OpenDocument {
  url: string
  label: string
  caption: string
  backHref?: string
}

// The padding makes a finger-sized target (44 px) on a phone; the margin gives the space back.
const titleClass = '-my-[11px] inline-block py-[11px] text-left font-semibold text-gray-900 underline-offset-4 hover:text-teal-800 hover:underline'
const outsideClass = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline underline-offset-4 sm:min-h-[32px]'
const listClass = 'm-0 list-none divide-y divide-stone-200 p-0'

const MEETING_KINDS = new Set(['decisions', 'meetings', 'topics', 'documents', 'meeting_documents'])
const DOCUMENT_NAMES: Record<string, string> = { agenda: 'Agenda', minutes: 'Minutes', attachment: 'Attachment' }

const day = (value: unknown) =>
  typeof value === 'string' ? formatDateOnly(value, { month: 'short', day: 'numeric', year: 'numeric' }) : null

/** Where and when, or what the kind says about itself. */
function metaLine(kind: string, r: RowResult): string {
  const m = r.metadata ?? {}
  if (kind === 'events') return [day(m.date), r.subtitle].filter(Boolean).join(' · ')
  if (kind === 'news') return [m.source ?? r.subtitle, day(m.date)].filter(Boolean).join(' · ')
  if (!MEETING_KINDS.has(kind)) return r.subtitle ?? ''
  // A record whose town isn't known names the body that met; its subtitle repeats the date and the outcome.
  const place = [m.jurisdiction ?? m.meeting_name, m.state_code].filter(Boolean).join(', ') || r.subtitle
  const what = kind === 'meeting_documents' ? DOCUMENT_NAMES[String(m.document_type).toLowerCase()] : null
  const outcome = kind === 'decisions' ? outcomeLabel(m.outcome) : null
  return [what, place, day(m.meeting_date ?? m.date ?? m.event_date), outcome].filter(Boolean).join(' · ')
}

/** An outside page, named for what it is. */
function outsideLink(kind: string, r: RowResult): { href: string; label: string } | null {
  const m = r.metadata ?? {}
  const [href, label] =
    kind === 'grant_opportunities' ? [m.external_url ?? r.url, 'View on Grants.gov']
    : kind === 'events' ? [m.source_url, 'View the event listing']
    : kind === 'public_help' ? (m.website_url ? [m.website_url, 'Visit the website'] : [m.source_url, 'View the source'])
    : MEETING_KINDS.has(kind) ? [null, '']
    : [r.url, 'View the source']
  return typeof href === 'string' && isWebUrl(href) ? { href, label } : null
}

function Row({ kind, r, query, onOpenDocument }: { kind: string; r: RowResult; query: string; onOpenDocument?: (d: OpenDocument) => void }) {
  const m = r.metadata ?? {}
  const meta = metaLine(kind, r)
  const passage = r.description?.trim() ?? ''
  const marked = passage.includes('<mark>')
  // With no marked passage the match is in the name or the place, so it is marked there; failing both, the record's own
  // words are shown.
  const inName = holdsWords(`${r.title} ${meta}`, query)
  const evidence = marked ? highlightSnippet(passage) : !inName && holdsWords(passage, query) ? markWords(passage, query) : null
  const title = marked ? r.title : markWords(r.title, query)
  const ours = r.url ? internalMeetingUrl(r.url) || (r.url.startsWith('/') ? r.url : null) : null
  const pdf = kind === 'meeting_documents' ? (m.document_url as string | undefined) || r.url : null
  const outside = outsideLink(kind, r)
  const video = kind === 'decisions' || kind === 'meetings' || kind === 'documents' ? (m.video_id ?? m.meeting_video_id) : null
  return (
    <li className="flex items-start gap-3 py-3 sm:gap-4">
      {kind === 'leaders' && <Face name={r.title} photo={m.photo_url} />}
      {video && (
        <div className="w-24 shrink-0 sm:w-36">
        <MeetingThumbnail
          videoId={String(video)}
          alt=""
          place={[m.jurisdiction, m.state_code].filter(Boolean).join(', ')}
          date={m.meeting_date ?? m.date ?? m.event_date}
          kind={inferThumbnailKind(r.title, kind === 'decisions' ? 'decision' : 'meeting')}
          className="rounded-lg"
        />
        </div>
      )}
      <div className="min-w-0 flex-1">
        {pdf && onOpenDocument ? (
          <button
            type="button"
            className={titleClass}
            onClick={() => onOpenDocument({ url: pdf, label: r.title, caption: meta, backHref: m.meeting_id ? `/meetings/${encodeURIComponent(String(m.meeting_id))}` : undefined })}
          >
            {title}
          </button>
        ) : ours ? (
          <Link to={ours} className={titleClass}>{title}</Link>
        ) : (
          <span className="font-semibold text-gray-900">{title}</span>
        )}
        {meta && <p className="text-sm text-gray-600">{marked ? meta : markWords(meta, query)}</p>}
        {evidence && <p className="mt-1 line-clamp-2 text-sm text-gray-700">{evidence}</p>}
        {outside && (
          <a href={outside.href} target="_blank" rel="noopener noreferrer" className={outsideClass}>
            {outside.label}
          </a>
        )}
      </div>
    </li>
  )
}

function Face({ name, photo }: { name: string; photo?: string | null }) {
  return (
    <span className="relative flex h-11 w-11 shrink-0 items-center justify-center overflow-hidden rounded-full bg-teal-700 font-semibold text-white" aria-hidden="true">
      {name.charAt(0)}
      {photo && <img src={photo} alt="" className="absolute inset-0 h-full w-full object-cover" onError={(e) => { e.currentTarget.style.display = 'none' }} />}
    </span>
  )
}

export function ResultRows({ kind, results, query, onOpenDocument }: {
  kind: string
  results: readonly RowResult[]
  query: string
  onOpenDocument?: (d: OpenDocument) => void
}) {
  return (
    <ul className={listClass}>
      {results.map((r, i) => (
        <Row key={`${r.url ?? r.title}-${i}`} kind={kind} r={r} query={query} onOpenDocument={onOpenDocument} />
      ))}
    </ul>
  )
}

/** Whether Follow can be offered: a city, a county, a town or a community, but not a Census area or a second row for the
 * government of the same name, which holds the meetings (`stands_in`). */
// eslint-disable-next-line react-refresh/only-export-components
export function canFollowPlace(m: RowResult['metadata']): boolean {
  if (!m?.jurisdiction_id) return false
  if (m.stands_in) return false
  return m.type === 'city' || m.type === 'county' || (m.type === 'town' && m.is_government !== false)
}

/** Towns and the other places a search found, each opening its page, with Follow and what it turns on (#3577). */
export function TownRows({ results, query }: { results: readonly RowResult[]; query: string }) {
  const reader = useReaderFollows()
  const followed = new Set(reader.follows.filter((f) => f.target_type === 'place').map((f) => f.target_id))
  return (
    <ul className={listClass}>
      {results.map((r, i) => {
        const m = r.metadata ?? {}
        const name = m.state_code ? `${r.title}, ${m.state_code}` : r.title
        const why = m.nickname ? <>Also called {markWords(String(m.nickname), query)}</>
          : m.zip_code ? <>In ZIP code <mark className="rounded bg-yellow-200 px-0.5 text-gray-900">{m.zip_code}</mark></>
          : null
        const district = m.type === 'special_district'
        // "Canon City" finds Cañon City, and "saint louis" St. Louis: the whole name is the match, however it was typed.
        const title = !m.zip_code && !m.nickname && namesAPlace(r, query)
          ? <><mark className="rounded bg-yellow-200 px-0.5 text-gray-900">{r.title}</mark>{name.slice(r.title.length)}</>
          : markWords(name, query)
        const people = Number(m.population) > 0 ? `${Number(m.population).toLocaleString()} people` : null
        return (
          <li key={m.jurisdiction_id ?? `${r.title}-${i}`} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-3" data-testid="search-place">
            <MapPinIcon className="hidden h-5 w-5 shrink-0 text-teal-700 sm:block" aria-hidden="true" />
            <div className="min-w-[min(100%,14rem)] flex-1">
              {/* A special district has no page yet (#2880): its name is plain words. */}
              {district || !m.jurisdiction_id
                ? <span className="font-semibold text-gray-900">{title}</span>
                : <Link to={townPath(m.jurisdiction_id)} className={`${titleClass} text-lg`}>{title}</Link>}
              <p className="text-sm text-gray-600">{[district ? r.subtitle : placeLine(r), people].filter(Boolean).join(' · ')}</p>
              {why && <p className="text-sm text-gray-700">{why}</p>}
              {district && m.website && isWebUrl(m.website) && (
                <a href={m.website} target="_blank" rel="noopener noreferrer" className={outsideClass}>Visit the website</a>
              )}
            </div>
            {canFollowPlace(m) && (
              <FollowTargetButton targetType="place" targetId={m.jurisdiction_id} name={name} showCount={false} quiet inRow
                following={reader.signedIn ? followed.has(m.jurisdiction_id) : undefined} />
            )}
          </li>
        )
      })}
    </ul>
  )
}

/** Our own topics first, each with Follow and the alerts it turns on (#3578); then themes raised in single meetings. */
export function TopicRows({ results, query, stateCode }: {
  results: readonly RowResult[]
  query: string
  stateCode?: string
}) {
  const reader = useReaderFollows()
  const followed = new Set(reader.follows.filter((f) => f.target_type === 'topic').map((f) => f.target_id))
  const own = results.filter((r) => r.metadata?.topic_slug)
  const raised = results.filter((r) => !r.metadata?.topic_slug)
  return (
    <>
      {own.length > 0 && (
        <ul className={listClass}>
          {own.map((r) => {
            const slug = String(r.metadata!.topic_slug)
            const why = r.description ?? ''
            const named = why.replace(/<\/?mark>/g, '') === r.title
            return (
              <li key={slug} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3" data-testid="search-topic">
                <ChatBubbleLeftRightIcon className="hidden h-5 w-5 shrink-0 text-teal-700 sm:block" aria-hidden="true" />
                <div className="min-w-[min(100%,14rem)] flex-1">
                  <Link to={`${r.url}${stateCode ? `?state=${stateCode}` : ''}`} className={`${titleClass} text-lg`}>
                    {named ? highlightSnippet(why) : r.title}
                  </Link>
                  {!named && why && <p className="text-sm text-gray-700">{highlightSnippet(why)}</p>}
                </div>
                <FollowTargetButton targetType="topic" targetId={slug} name={r.title} showCount={false} quiet
                  following={reader.signedIn ? followed.has(slug) : undefined} />
              </li>
            )
          })}
        </ul>
      )}
      {raised.length > 0 && (
        <div className={own.length > 0 ? 'border-t border-stone-200' : undefined}>
          <ResultRows kind="topics" results={raised} query={query} />
        </div>
      )}
    </>
  )
}

/** The white card a list sits in. */
export function ResultCardBox({ children }: { children: ReactNode }) {
  return <div className="mb-6 rounded-2xl border border-stone-200 bg-white px-4 py-1 sm:px-6">{children}</div>
}
