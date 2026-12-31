import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  DocumentTextIcon,
  ClipboardDocumentListIcon,
  ArrowsRightLeftIcon,
  ArrowTopRightOnSquareIcon,
} from '@heroicons/react/24/outline'
import { fetchPlaceMeetingDocuments, type PlaceMeetingDocuments } from '../api/meetingDocuments'
import { withSpan } from '../instrumentation'
import {
  DocumentViewerProvider,
  useDocumentViewer,
} from '../components/DocumentViewerContext'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import { isSavedCopy, opensElsewhere } from '../utils/officialDocuments'

/**
 * A place's agendas and minutes, on its town Meetings page (#4204, #5714): the newest meetings with a file as open rows,
 * then every one by year, which loads only when the reader opens it. Both come from
 *   GET /api/jurisdiction/{jurisdiction_id}/meeting-documents
 * (the first with `limit`, so the page doesn't fetch a place's whole history to show six rows).
 *
 * A button opens the file in the shared DocumentViewer dialog (DocumentViewerContext).
 */

type MeetingDocument = PlaceMeetingDocuments['documents'][number]

import { agendaOrMinutesSummary, formatDate } from './meetingDocumentsSummary'
export { agendaOrMinutesSummary }

/** How many meetings show without opening anything. */
const NEWEST = 6

/** Derive the 4-digit calendar year (string) from an ISO-ish date. */
function yearOf(docDate: string | null): string {
  // doc_date is "YYYY-MM-DD"; the year is the leading 4 chars.
  const match = /^(\d{4})/.exec(docDate ?? '')
  return match ? match[1] : 'Undated'
}

/** Human label for a document type ("agenda" -> "Agenda"). */
function typeLabel(documentType: string): string {
  if (!documentType) return 'Document'
  if (documentType === 'packet') return 'Agenda packet'
  return documentType.charAt(0).toUpperCase() + documentType.slice(1)
}

/**
 * A clickable document chip. Opens the document in the shared inline viewer when a
 * DocumentViewerProvider is mounted and the viewer can draw the file; a Word file or a
 * web page opens where it is published, in a new tab, and the chip says so (#5880).
 */
function DocumentChip({
  document,
  label,
  caption,
  backHref,
}: {
  document: MeetingDocument
  label: string
  caption: string
  backHref?: string
}) {
  const viewer = useDocumentViewer()
  const isAgenda = document.document_type.toLowerCase() === 'agenda'
  const Icon = isAgenda ? ClipboardDocumentListIcon : DocumentTextIcon
  const style =
    'inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-[#0f766e] bg-teal-50 px-4 text-sm font-semibold text-[#115e59] no-underline transition-colors hover:bg-teal-100'
  const opened = () =>
    withSpan('meeting_documents.open_document', () => {}, {
      'document.type': document.document_type,
      'document.source': document.source ?? '',
    })

  if (viewer && document.opens_here !== false) {
    return (
      <button
        type="button"
        aria-label={`${label}, ${caption}`}
        onClick={(e) => {
          opened()
          viewer.openDocument(
            { url: document.document_url, label: typeLabel(document.document_type), caption, backHref },
            e.currentTarget,
          )
        }}
        className={style}
      >
        <Icon aria-hidden="true" className="h-4 w-4" />
        {label}
      </button>
    )
  }

  return (
    <a
      href={document.document_url}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={`${label}, ${caption}. ${opensElsewhere(document.document_url)}`}
      title={opensElsewhere(document.document_url)}
      onClick={opened}
      className={style}
    >
      <Icon aria-hidden="true" className="h-4 w-4" />
      {label}
      <ArrowTopRightOnSquareIcon aria-hidden="true" className="h-4 w-4" />
    </a>
  )
}

function MeetingRow({
  group,
  jurisdictionId,
}: {
  group: PlaceMeetingDocuments
  jurisdictionId: string
}) {
  const board = group.body_name?.trim() || null
  const day = group.doc_date ? formatDate(group.doc_date) : 'Date not known'
  const caption = board ? `${board} • ${day}` : day
  // A copy archive.org saved says so: it is not the government's own page (#5880).
  const savedCopy = group.documents.find((doc) => isSavedCopy(doc.document_url) && doc.source_label)
  // Only meetings matched to an AI summary have a detail page to link back to.
  const backHref = group.event_meeting_id
    ? `/meetings/${encodeURIComponent(group.event_meeting_id)}`
    : undefined
  // Two agendas of one meeting are numbered, so the buttons can be told apart.
  const named = group.documents.map((doc) => {
    const same = group.documents.filter((other) => other.document_type === doc.document_type)
    return same.length > 1 ? `${typeLabel(doc.document_type)} ${same.indexOf(doc) + 1}` : typeLabel(doc.document_type)
  })
  return (
    <div className="flex flex-col gap-3 border-b border-stone-100 px-4 py-3 last:border-b-0 sm:flex-row sm:items-center sm:justify-between" data-testid="document-row">
      <div className="min-w-0">
        {/* A board we don't know is said to be unknown; the date then leads the row. */}
        <p className="m-0 break-words font-semibold text-stone-900">{board ?? day}</p>
        <p className="m-0 text-sm text-stone-600">{board ? day : 'Board not named'}</p>
        {savedCopy && <p className="m-0 text-sm text-stone-600">{savedCopy.source_label}</p>}
      </div>
      <div className="flex flex-wrap gap-2">
        {group.documents.map((doc, idx) => (
          <DocumentChip
            key={`${doc.document_type}-${idx}`}
            document={doc}
            label={named[idx]}
            caption={isSavedCopy(doc.document_url) && doc.source_label ? `${caption} • ${doc.source_label}` : caption}
            backHref={backHref}
          />
        ))}
        {/* Only meetings matched to an AI summary can be compared. */}
        {group.event_meeting_id && (
          <Link
            to={`/jurisdiction/${encodeURIComponent(jurisdictionId)}/meetings/${encodeURIComponent(group.event_meeting_id)}/compare`}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-stone-300 bg-white px-4 text-sm font-semibold text-[#0f766e] no-underline transition-colors hover:bg-teal-50"
          >
            <ArrowsRightLeftIcon aria-hidden="true" className="h-4 w-4" />
            Compare with summary
          </Link>
        )}
      </div>
    </div>
  )
}

/**
 * One line per year, opened by the reader (#4204). A city can have a thousand of these; drawn in full they ran to more than a
 * hundred screens and pushed everything after them out of reach.
 */
export function DocumentYears({ years, jurisdictionId }: { years: { year: string; meetings: PlaceMeetingDocuments[] }[]; jurisdictionId: string }) {
  return (
    <div className="overflow-hidden rounded-2xl border border-stone-200 bg-white" data-testid="document-years">
      {years.map(({ year, meetings }) => (
        <details key={year} className="border-b border-stone-200 last:border-b-0">
          <summary className="cursor-pointer px-4 py-3 text-lg font-bold text-stone-900 hover:bg-stone-50">
            {year}{' '}
            <span className="text-sm font-normal text-stone-600">
              {meetings.length.toLocaleString()} meeting{meetings.length === 1 ? '' : 's'}
            </span>
          </summary>
          <div className="border-t border-stone-100">
            {meetings.map((group, idx) => (
              <MeetingRow key={`${group.doc_date}-${group.body_name ?? idx}`} group={group} jurisdictionId={jurisdictionId} />
            ))}
          </div>
        </details>
      ))}
    </div>
  )
}

/** Meetings by year. The API already sorts newest first, and that order is kept. */
// eslint-disable-next-line react-refresh/only-export-components
export function groupByYear(meetings: PlaceMeetingDocuments[]): { year: string; meetings: PlaceMeetingDocuments[] }[] {
  const years: { year: string; meetings: PlaceMeetingDocuments[] }[] = []
  for (const meeting of meetings) {
    const year = yearOf(meeting.doc_date)
    let bucket = years.find((y) => y.year === year)
    if (!bucket) {
      bucket = { year, meetings: [] }
      years.push(bucket)
    }
    bucket.meetings.push(meeting)
  }
  return years
}

function LoadError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="mt-3 flex flex-wrap items-center gap-3 rounded-2xl border border-stone-200 bg-white p-4">
      <p className="m-0 text-stone-700">We couldn’t load the agendas and minutes.</p>
      <button type="button" onClick={onRetry} className="min-h-[44px] rounded-full border border-stone-300 px-4 text-sm font-semibold text-[#0f766e] hover:bg-teal-50">
        Try again
      </button>
    </div>
  )
}

/** Every meeting with a file, by year. Nothing is asked of the API until the reader opens it. */
function AllByYear({ jurisdictionId }: { jurisdictionId: string }) {
  const [opened, setOpened] = useState(false)
  const { data, isError, refetch } = useQuery({
    queryKey: ['meeting-documents', jurisdictionId],
    queryFn: () => fetchPlaceMeetingDocuments(jurisdictionId),
    enabled: opened,
  })
  const years = useMemo(() => groupByYear(data?.meetings ?? []), [data])
  return (
    <details className="mt-3" data-testid="all-documents" onToggle={(e) => e.currentTarget.open && setOpened(true)}>
      <summary className="cursor-pointer py-2.5 font-semibold text-[#0f766e]">All agendas and minutes, by year</summary>
      {data ? (
        <DocumentYears years={years} jurisdictionId={jurisdictionId} />
      ) : isError ? (
        <LoadError onRetry={() => void refetch()} />
      ) : (
        opened && <PanelSkeleton what="all the agendas and minutes" minHeight={160} />
      )}
    </details>
  )
}

/** A place's agendas and minutes on its Meetings page: the newest first, then all of them by year (#4204, #5714). */
export default function TownDocuments({ jurisdictionId }: { jurisdictionId: string }) {
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['meeting-documents', jurisdictionId, 'newest', NEWEST],
    queryFn: () => fetchPlaceMeetingDocuments(jurisdictionId, NEWEST),
    enabled: Boolean(jurisdictionId),
  })
  const newest = data?.meetings.slice(0, NEWEST) ?? []
  // With `limit` the counts are still those of the whole place.
  const more = (data?.meeting_count ?? 0) > newest.length

  return (
    <DocumentViewerProvider>
      <section id="documents" aria-labelledby="documents-heading" className="mt-10 scroll-mt-20" data-testid="town-documents">
        <h2 id="documents-heading" className="text-2xl font-bold text-gray-900">
          Agendas and minutes
        </h2>
        {/* meeting_count counts only meetings with a file, not recordings, so the line counts files (#3558). */}
        {data && data.document_count > 0 && (
          <p className="mt-1 text-sm font-medium text-gray-500">{agendaOrMinutesSummary(data.document_count)}</p>
        )}
        {isLoading && <PanelSkeleton what="the agendas and minutes" minHeight={420} />}
        {!data && isError && <LoadError onRetry={() => void refetch()} />}
        {data && newest.length === 0 && (
          <p className="mt-2 text-gray-600">No agendas or minutes on file for this place yet.</p>
        )}
        {newest.length > 0 && (
          <div className="mt-3 overflow-hidden rounded-2xl border border-stone-200 bg-white" data-testid="newest-documents">
            {newest.map((group, idx) => (
              <MeetingRow key={`${group.doc_date}-${group.body_name ?? idx}`} group={group} jurisdictionId={jurisdictionId} />
            ))}
          </div>
        )}
        {more && <AllByYear jurisdictionId={jurisdictionId} />}
      </section>
    </DocumentViewerProvider>
  )
}
