// A topic's moments in this town's own meetings (#4632): the newest few meetings where it came up, each with the words
// said and a link to that second of the recording. Animal shelters first, at the owner's ask (2026-12-17).
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchTopicPlaceMeetings, type TopicPlaceMeetings } from '../../api/topics'
import type { PlaceIdentity } from '../../api/places'
import LoadError from '../../components/loading/LoadError'
import HowCalculated from '../../components/stance/HowCalculated'
import { highlightSnippet } from '../../lib/highlight'
import { storyHref } from '../../utils/storyPath'
import { ANIMAL_SHELTERS, dedupeTopicMoments, momentLink, ownRows, type TopicRef } from '../../utils/townTopicMoments'
import { shortDate } from '../../utils/townPaths'

const SHOWN = 3
const FETCH_LIMIT = 10
// Guard against unredacted severe slurs appearing inside front-page auto-caption preview cards.
const PREVIEW_SLUR_RE = /\b(nigg(?:er|a)s?|fagg?ots?|kikes?|spics?|chinks?)\b/i

export function basisCaption(placeName: string, topic: TopicRef, rows: ReturnType<typeof ownRows>, total: number): string {
  const hasDocs = rows.some((r) => r.kind === 'document')
  const hasMeetings = rows.some((r) => r.kind !== 'document')
  const where =
    hasDocs && hasMeetings
      ? 'whose automatic captions or meeting minutes and agendas'
      : hasDocs
        ? 'whose meeting minutes and agendas'
        : 'whose automatic captions'
  const quoteNote =
    hasDocs && hasMeetings
      ? 'as captioned or printed; captions can mishear words'
      : hasDocs
        ? 'as printed in the document'
        : 'as captioned; captions can mishear words'
  return `Meetings of ${placeName}'s own government ${where} use the topic's words${topic.words ? ` (for example ${topic.words})` : ''}, newest first. The quote is the passage that matched, ${quoteNote}. Residents named in the record are shown as "First L." and home addresses are removed. ${total.toLocaleString()} items in all.`
}

export function TopicMomentsBody({
  data,
  place,
  topic,
  compact = false,
}: {
  data: TopicPlaceMeetings
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name' | 'state_code' | 'jurisdiction_type'>
  topic: TopicRef
  /** One topic in a list of topics (#5248): the newest passage only, under a smaller heading. */
  compact?: boolean
}) {
  const rows = dedupeTopicMoments(ownRows(data, place.jurisdiction_id)).slice(0, compact ? 1 : SHOWN)
  if (rows.length === 0) return null
  const headingId = `town-topic-${topic.slug}`
  const city = place.jurisdiction_type === 'city' || place.jurisdiction_type === 'town' ? place.name : null
  const query = new URLSearchParams()
  if (city) query.set('city', city)
  // A count of "meetings" only when it counts no documents and the link opens this town: a county's link is statewide.
  const countsMeetings = city != null && data.document_total === 0 && data.total > rows.length
  const Heading = compact ? 'h3' : 'h2'
  return (
    <section className={compact ? 'min-w-0' : 'mt-10 border-t-2 border-gray-900 pt-5'} aria-labelledby={headingId} data-testid="town-topic-moments">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex items-baseline gap-2">
          <Heading id={headingId} className={`${compact ? 'text-base' : 'text-xl'} font-bold text-gray-900`}>
            {compact ? topic.label : `${topic.label} in ${place.name}’s meetings`}
          </Heading>
          <HowCalculated caption={{ basis: basisCaption(place.name, topic, rows, data.total) }} />
        </div>
        {place.state_code && (
          <Link to={storyHref(topic.slug, place.state_code, query)} className={`font-semibold text-teal-800 hover:underline${compact ? ' text-sm' : ''}`}>
            {countsMeetings ? `All ${data.total.toLocaleString()} meetings →` : 'More on this topic →'}
          </Link>
        )}
      </div>
      <ul className="space-y-4">
        {rows.map((m) => {
          const link = momentLink(m)
          const docKind =
            m.kind === 'document' && m.document_type
              ? m.document_type.charAt(0).toUpperCase() + m.document_type.slice(1)
              : null
          return (
            <li key={m.meeting_id} className="border-l-4 border-gray-300 pl-3">
              <p className="text-sm text-gray-600">
                {m.meeting_date ? shortDate(m.meeting_date) : 'Date not recorded'}
                {m.meeting_title ? ` · ${m.meeting_title}` : ''}
                {docKind ? ` · ${docKind}` : ''}
              </p>
              {m.snippet && (
                PREVIEW_SLUR_RE.test(m.snippet) ? (
                  <p className="mt-1 text-sm italic text-gray-600">
                    Excerpt omitted from preview; open the meeting record to review the source.
                  </p>
                ) : (
                  <blockquote className={`mt-1 text-gray-900${compact ? ' line-clamp-4' : ''}`}>
                    “{highlightSnippet(m.snippet)}”
                    {m.speaker_label && <span className="text-sm text-gray-600"> ({m.speaker_label})</span>}
                  </blockquote>
                )
              )}
              {link.href &&
                (link.external ? (
                  <a
                    href={link.href}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="mt-1 inline-block text-sm font-semibold text-teal-800 hover:underline"
                  >
                    {link.label} ↗
                  </a>
                ) : (
                  <Link to={link.href} className="mt-1 inline-block text-sm font-semibold text-teal-800 hover:underline">
                    {link.label} →
                  </Link>
                ))}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

/** The block on the town front page: nothing while loading or when the place has no such meetings. */
export default function TownTopicMoments({
  place,
  topic = ANIMAL_SHELTERS,
}: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name' | 'state_code' | 'jurisdiction_type'>
  topic?: TopicRef
}) {
  const state = place.state_code ?? ''
  const q = useQuery({
    queryKey: ['town', 'topic-moments', topic.topicId, place.jurisdiction_id, 'with-docs'],
    queryFn: () => fetchTopicPlaceMeetings(topic.topicId, state, [place.jurisdiction_id], FETCH_LIMIT, true),
    enabled: state.length === 2,
    staleTime: 10 * 60_000,
    retry: 1,
  })
  if (q.isError || q.data?.available === false) return <LoadError what={`the ${topic.label.toLowerCase()} meetings`} onRetry={() => void q.refetch()} />
  if (!q.data) return null
  return <TopicMomentsBody data={q.data} place={place} topic={topic} />
}
