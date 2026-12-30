// A meeting's agenda and minutes, near the top of its page (#5714). A file that is this meeting's own is a button that
// opens it on our page. A file of the same place and day that we can't tie to the meeting is kept apart and says so. With
// no file, the page says so.
import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ClipboardList, ExternalLink, FileText, Files } from 'lucide-react'
import { fetchOfficialDocuments, type OfficialDocument, type OfficialDocumentsResponse } from '../../api/meetingDocuments'
import { withSpan } from '../../instrumentation'
import { documentButtons, documentTarget, firstAndRest, type DocumentButton } from '../../utils/officialDocuments'
import { townPath } from '../../utils/townPaths'
import { DocumentViewerProvider, useDocumentViewer } from '../DocumentViewerContext'

export interface OfficialDocumentsProps {
  /** A YouTube id, or 'openpublica:<meeting id>'. */
  videoId: string
  townName?: string | null
  townId?: string | null
}

const FOCUS = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0f766e]'
const BUTTON = `flex min-h-[44px] w-full items-center gap-3 rounded-2xl border px-4 py-2 text-left text-[#115e59] no-underline ${FOCUS}`
const OWN = 'border-[#0f766e] bg-teal-50 hover:bg-teal-100'
const OTHER = 'border-stone-300 bg-white hover:bg-stone-50'
const PLAIN_BUTTON = `inline-flex min-h-[44px] items-center rounded-full border border-stone-300 bg-white px-4 text-sm font-semibold text-[#0f766e] hover:bg-teal-50 ${FOCUS}`

const ICONS = { agenda: ClipboardList, minutes: FileText, packet: Files }

function FileButton({ button, tied }: { button: DocumentButton; tied: boolean }) {
  const look = tied ? OWN : OTHER
  const viewer = useDocumentViewer()
  const { doc, label, detail } = button
  const Icon = ICONS[doc.document_type] ?? FileText
  const here = doc.opens_here && viewer
  const opened = () =>
    withSpan('meeting_documents.open_document', () => {}, {
      'document.type': doc.document_type,
      'document.match_basis': doc.match_basis,
      'document.opens_here': doc.opens_here,
    })
  const words = (
    <>
      <Icon size={20} aria-hidden="true" className="shrink-0" />
      <span className="min-w-0">
        <span className="block break-words text-base font-bold">{label}</span>
        {detail && <span className="line-clamp-2 break-words text-sm font-normal text-stone-700">{detail}</span>}
        {!here && <span className="block text-sm font-normal text-stone-700">Opens the original in a new tab</span>}
      </span>
      {!here && <ExternalLink size={16} aria-hidden="true" className="shrink-0" />}
    </>
  )
  if (!here) {
    return (
      <a href={doc.document_url} target="_blank" rel="noopener noreferrer" onClick={opened} className={`${BUTTON} ${look}`} data-testid="official-document">
        {words}
      </a>
    )
  }
  return (
    <button
      type="button"
      onClick={(e) => {
        opened()
        viewer.openDocument(documentTarget(doc, tied), e.currentTarget)
      }}
      className={`${BUTTON} ${look}`}
      data-testid="official-document"
    >
      {words}
    </button>
  )
}

/** `tied`: the files are this meeting's own. */
function FileList({ docs, tied }: { docs: OfficialDocument[]; tied: boolean }) {
  const [all, setAll] = useState(false)
  const buttons = documentButtons(docs, tied)
  const { first, rest } = firstAndRest(buttons)
  return (
    <>
      <ul className="m-0 mt-2 flex list-none flex-col gap-2 p-0 sm:flex-row sm:flex-wrap">
        {(all ? buttons : first).map((button) => (
          <li key={`${button.doc.document_type} ${button.doc.document_url}`} className="min-w-0 sm:max-w-sm">
            <FileButton button={button} tied={tied} />
          </li>
        ))}
      </ul>
      {rest.length > 0 && (
        <button type="button" aria-expanded={all} onClick={() => setAll(!all)} className={`mt-2 ${PLAIN_BUTTON}`}>
          {all ? 'Show fewer' : 'Show more'}
        </button>
      )}
    </>
  )
}

/** The section in each of its states: no data yet, a failed request, or the files we hold. */
export function OfficialDocumentsView({
  data,
  failed,
  onRetry,
  townName,
  townId,
}: {
  data?: OfficialDocumentsResponse
  failed: boolean
  onRetry: () => void
  townName?: string | null
  townId?: string | null
}) {
  const heading = useId()
  const own = data?.documents ?? []
  const sameDay = data?.same_day ?? []
  return (
    <section aria-labelledby={heading} className="rounded-2xl border border-stone-200 bg-white p-3 sm:p-4" data-testid="official-documents">
      <h2 id={heading} className="m-0 text-lg font-bold text-stone-900">
        Agenda and minutes
      </h2>
      {!data && !failed && (
        // About the height of the two buttons to come, so the page doesn't jump.
        <div role="status" aria-label="Loading the agenda and minutes" className="mt-2 flex flex-col gap-2 sm:flex-row" data-testid="official-documents-loading">
          <span className="block h-11 animate-pulse rounded-2xl bg-stone-100 sm:w-52" />
          <span className="block h-11 animate-pulse rounded-2xl bg-stone-100 sm:w-52" />
        </div>
      )}
      {!data && failed && (
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <p className="m-0 text-base text-stone-700">We couldn’t load the agenda and minutes.</p>
          <button type="button" onClick={onRetry} className={PLAIN_BUTTON}>
            Try again
          </button>
        </div>
      )}
      {data && own.length > 0 && <FileList docs={own} tied />}
      {data && own.length === 0 && (
        <p className="m-0 mt-1 text-base text-stone-600">
          {sameDay.length > 0
            ? 'We don’t have an agenda or minutes we can tie to this meeting.'
            : 'We don’t have an agenda or minutes for this meeting.'}
        </p>
      )}
      {data && own.length === 0 && townId && (
        <Link to={`${townPath(townId, 'meetings')}#documents`} className={`inline-flex min-h-[44px] items-center font-semibold text-[#0f766e] underline underline-offset-2 ${FOCUS}`}>
          All agendas and minutes for {townName || 'this town'}
        </Link>
      )}
      {sameDay.length > 0 && (
        <details className="mt-2" data-testid="same-day-documents">
          <summary className={`cursor-pointer py-2.5 font-semibold text-stone-800 ${FOCUS}`}>
            Other files from {townName || 'this town'} that day
          </summary>
          <p className="m-0 text-sm text-stone-700">We can’t tell which meeting these files belong to.</p>
          <FileList docs={sameDay} tied={false} />
        </details>
      )}
    </section>
  )
}

function Documents({ videoId, townName, townId }: OfficialDocumentsProps) {
  const { data, isError, refetch } = useQuery({
    queryKey: ['official-documents', videoId],
    queryFn: () => fetchOfficialDocuments(videoId),
    enabled: Boolean(videoId),
    staleTime: 10 * 60 * 1000,
    retry: 1,
  })
  if (!videoId) return null
  return <OfficialDocumentsView data={data} failed={isError} onRetry={() => void refetch()} townName={townName} townId={townId} />
}

export default function OfficialDocuments(props: OfficialDocumentsProps) {
  const viewer = useDocumentViewer()
  // The page may already hold the viewer (the decision and meeting pages do); two would open two dialogs.
  const body = <Documents key={props.videoId} {...props} />
  return viewer ? body : <DocumentViewerProvider>{body}</DocumentViewerProvider>
}
