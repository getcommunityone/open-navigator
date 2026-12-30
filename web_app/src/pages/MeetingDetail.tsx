import { useScrollToHash } from '../hooks/useScrollToHash'
import { useLocation, useParams, useSearchParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { expandStateName } from '../utils/formatters'
import MeetingPlayer from '../components/MeetingPlayer'
import { BillsMentioned } from '../components/bills/MeetingBillLinks'
import { pickHeadline, type HeadlineFields } from '../components/HeadlineSummary'
import AnalysisProvenance, { type Provenance } from '../components/AnalysisProvenance'
import { parseTimestamp } from '../lib/timestamp'
import { MeetingVideoProvider, EvidenceLink, WatchRecordingLink } from '../components/MeetingVideoContext'
import MeetingDecisions from '../components/record/MeetingDecisions'
import MoreMeetings from '../components/record/MoreMeetings'
import { MeetingResult } from '../components/record/RecordResult'
import OnThisPage from '../components/record/OnThisPage'
import RecordSource from '../components/record/RecordSource'
import RecordTop, { WATCH_CLASS } from '../components/record/RecordTop'
import RecordTrail from '../components/record/RecordTrail'
import { mainTopic, meetingName } from '../components/record/recordText'
import { meetingEntryId } from '../lib/savedDecisions'
import { townPath } from '../utils/townPaths'
import { DocumentViewerProvider, useDocumentViewer } from '../components/DocumentViewerContext'
import OpenPublicaPanel from '../components/OpenPublicaPanel'
import RecordActions from '../components/actions/RecordActions'
import DiscussionBreakdown from '../components/meeting/DiscussionBreakdown'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import PageSkeleton from '../components/loading/PageSkeleton'
import MeetingSummarySection, {
  OpenPublicaSummarySection,
  type MeetingOpenPublicaCopy,
  type MeetingSummaryData,
} from '../components/MeetingSummarySection'
import {
  ArrowLeftIcon,
  BanknotesIcon,
  DocumentTextIcon,
  DocumentIcon,
} from '@heroicons/react/24/outline'

interface MeetingDecision {
  event_decision_id: string
  headline?: string | null
  outcome?: string | null
  primary_theme?: string | null
  /** The recorded count; null when the record gives none (#5569). */
  vote_yes?: number | null
  vote_no?: number | null
}

interface MeetingFinancialItem {
  event_financial_item_id: string
  financial_item_id?: string | null
  event_description?: string | null
  amount?: number | null
  amount_type?: string | null
}

interface MeetingDocument {
  document_type: string
  document_url: string
  doc_date?: string | null
  body_name?: string | null
}

interface MeetingDetailData extends HeadlineFields {
  event_meeting_id: number
  c1_event_id?: string | null
  body_name?: string | null
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  state?: string | null
  state_code?: string | null
  meeting_date?: string | null
  meeting_type?: string | null
  video_id?: string | null
  /** The town's page and name, when we can vouch for them (#5569). */
  jurisdiction_id?: string | null
  jurisdiction_place_name?: string | null
  has_agenda?: boolean
  has_minutes?: boolean
  documents?: MeetingDocument[]
  decisions: MeetingDecision[]
  financial_items: MeetingFinancialItem[]
  /** How the meeting's AI summary was made (#1099); facts the run didn't record are absent. */
  provenance?: Provenance | null
  /** The one summary shown under the video (#3090); null when no source has one. */
  summary?: MeetingSummaryData | null
  /** What the transcript under the summary is made of: Claude Pass 2's speaker turns, else caption cues (#3090). */
  transcript_kind?: 'speaker_turns' | 'captions'
  /** Open Publica's copy of the same meeting (#3218): its summary shows under ours, credited. */
  openpublica?: MeetingOpenPublicaCopy | null
}

function money(value?: number | null): string {
  if (value == null) return '—'
  const sign = value < 0 ? '-' : ''
  const n = Math.abs(value)
  if (n >= 1_000_000) return `${sign}$${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1_000) return `${sign}$${(n / 1_000).toFixed(1)}K`
  return `${sign}$${n.toLocaleString(undefined, { maximumFractionDigits: 0 })}`
}

function pickDoc(docs: MeetingDocument[], type: string): MeetingDocument | undefined {
  return docs.find((d) => d.document_type === type)
}

function DocLinkChip({ label, url }: { label: string; type: string; url: string }) {
  const viewer = useDocumentViewer()
  if (viewer) {
    return (
      <button
        type="button"
        onClick={() => viewer.openDocument({ url, label })}
        className="flex min-h-[44px] items-center gap-1.5 font-medium text-[#1d6b5f] hover:text-[#155448] sm:min-h-0"
      >
        <DocumentTextIcon className="h-4 w-4" />
        {label}
      </button>
    )
  }
  return (
    <a
      href={url}
      target="_blank"
      rel="noopener noreferrer"
      className="flex min-h-[44px] items-center gap-1.5 font-medium text-[#1d6b5f] hover:text-[#155448] sm:min-h-0"
    >
      <DocumentTextIcon className="h-4 w-4" />
      {label}
    </a>
  )
}

function MutedDocChip({ label, title }: { label: string; title?: string }) {
  return (
    <span className="flex cursor-default items-center gap-1.5 text-[#576664]" title={title}>
      <DocumentIcon className="h-4 w-4 opacity-60" />
      {label}
    </span>
  )
}

function MeetingDetailBody() {
  const { id } = useParams<{ id: string }>()
  const location = useLocation()
  const [searchParams] = useSearchParams()
  const highlightItem = searchParams.get('item') // financial_item_id to spotlight
  const startAt = parseTimestamp(searchParams.get('t')) // a citation's moment in the recording (#240)

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['meeting', id],
    enabled: !!id,
    queryFn: async () => {
      const res = await api.get(`/meeting/${id}`)
      return res.data as MeetingDetailData
    },
  })

  // #3399: /meetings/:id#summary and #transcript scroll to those sections once the page has loaded.
  useScrollToHash(Boolean(data))

  if (isLoading) {
    return (
      <div className="min-h-screen page-bg py-8">
        <PageSkeleton what="the meeting" />
      </div>
    )
  }

  if (isError || !data) {
    const msg = (error as { message?: string } | undefined)?.message || 'This meeting could not be loaded.'
    return (
      <div className="min-h-screen page-bg py-8">
        <div className="max-w-4xl mx-auto px-4">
          <div className="bg-red-50 border border-red-200 rounded-lg p-8 text-center">
            <div className="text-red-600 text-5xl mb-4">⚠️</div>
            <h3 className="text-lg font-semibold text-red-900 mb-2">Meeting not found</h3>
            <p className="text-red-700 mb-4">{msg}</p>
            <Link
              to="/search"
              className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 transition-colors"
            >
              <ArrowLeftIcon className="h-5 w-5" />
              Back to Search
            </Link>
          </div>
        </div>
      </div>
    )
  }

  const townName = data.jurisdiction_place_name || data.jurisdiction_name || null
  const place = [data.jurisdiction_name || townName, expandStateName(data.state || data.state_code)].filter(Boolean).join(', ')
  const title = meetingName(data.body_name, data.meeting_date)
  const pagePath = `/meetings/${data.event_meeting_id}`
  // The AI headline (#1846) fills the Summary section under the video only when there is no summary (#3090).
  const headline = pickHeadline(data.decisions.length > 0, data)
  const reportAbout = { recordId: String(data.event_meeting_id), stateCode: data.state_code, place: data.jurisdiction_name }
  const docs = data.documents ?? []
  const agenda = pickDoc(docs, 'agenda')
  const minutes = pickDoc(docs, 'minutes')
  const highlightFinancial = highlightItem
    ? data.financial_items.find((fi) => fi.financial_item_id === highlightItem)
    : undefined
  const playerTargetText = highlightFinancial?.event_description || undefined

  // Open Publica's links and transcript of the same recording (#2191, #3218), under the video (#5713). Its summary shows
  // with ours: the main one when we hold none, else "Summary from OpenPublica" under ours.
  const openPublicaLinks = <OpenPublicaPanel videoId={data.video_id} showSummary={false} />

  const content = (
    <div className="min-h-screen page-bg pb-8 pt-3 sm:pt-8">
      {/* The "i" buttons keep their size; on a phone their touch area is 44 px. */}
      <div className="max-w-4xl mx-auto px-4 max-sm:[&_.how-calculated-btn]:relative max-sm:[&_.how-calculated-btn]:z-10 max-sm:[&_.how-calculated-btn]:after:absolute max-sm:[&_.how-calculated-btn]:after:-inset-[14px] max-sm:[&_.how-calculated-btn]:after:content-['']">
        <RecordTrail
          items={[
            { label: 'Home', to: '/' },
            ...(data.jurisdiction_id && townName ? [{ label: townName, to: townPath(data.jurisdiction_id) }] : []),
            { label: title },
          ]}
        />

        {/* The same top as a decision's page (#5569), with the meeting's own title and its decisions by result. */}
        <RecordTop
          key={data.event_meeting_id}
          title={title}
          topic={mainTopic(data.decisions)}
          town={{ label: place, id: data.jurisdiction_id, name: townName, stateCode: data.state_code }}
          kind={data.meeting_type}
          videoId={data.video_id}
          result={<MeetingResult decisions={data.decisions} />}
          watch={<WatchRecordingLink className={WATCH_CLASS} />}
          save={{ id: meetingEntryId(pagePath), headline: title, place, date: data.meeting_date ?? null }}
          path={pagePath}
        >
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
            {data.has_agenda && agenda ? (
              <DocLinkChip label="Agenda" type="agenda" url={agenda.document_url} />
            ) : (
              <MutedDocChip
                label="No agenda"
                title="We don’t have an agenda for this meeting yet."
              />
            )}
            {data.has_minutes && minutes ? (
              <DocLinkChip label="Minutes" type="minutes" url={minutes.document_url} />
            ) : (
              <MutedDocChip
                label="Minutes not yet published"
                title="We don’t have the minutes for this meeting yet."
              />
            )}
          </div>
          <RecordSource of={title} />
        </RecordTop>

        <OnThisPage
          parts={[
            ...(data.decisions.length > 0 ? [{ id: 'decisions', label: 'Decisions' }] : []),
            { id: 'summary', label: 'Summary' },
            ...(data.video_id ? [{ id: 'transcript', label: 'Transcript' }] : []),
            ...(data.financial_items.length > 0 ? [{ id: 'money', label: 'Money' }] : []),
          ]}
        />

        {/* Decisions */}
        {data.decisions.length > 0 && (
          <section id="decisions" aria-labelledby="meeting-decisions-h" className="mb-6 scroll-mt-4 rounded-2xl border border-stone-200 bg-white px-4 py-5 sm:px-6">
            <h2 id="meeting-decisions-h" className="m-0 text-xl font-bold text-stone-900">
              Decisions at this meeting <span className="font-sans text-base font-normal text-stone-700">({data.decisions.length})</span>
            </h2>
            <div className="mt-1">
              <MeetingDecisions decisions={data.decisions} />
            </div>
          </section>
        )}

        {/* Recording + transcript */}
        {data.video_id && (
          // Wider than the page's text on a big screen, so the video and the words beside it both have room (#5678).
          <div className="xl:-mx-24">
            <MeetingPlayer
              videoId={data.video_id}
              caption={title}
              targetText={playerTargetText}
              startAt={startAt}
              link={location}
              summary={
                <>
                  <MeetingSummarySection summary={data.summary} headline={headline} report={reportAbout} />
                  <OpenPublicaSummarySection copy={data.openpublica} mainSource={data.summary?.source} />
                </>
              }
              underVideo={openPublicaLinks}
              transcriptKind={data.transcript_kind}
              meetingId={data.event_meeting_id}
            />
          </div>
        )}

        {/* No recording: the summary still shows, or "No summary yet" (#3090). */}
        {!data.video_id && (
          <div className="bg-white rounded-lg shadow-sm px-6 pb-6 pt-1 mb-6">
            <MeetingSummarySection summary={data.summary} headline={headline} report={reportAbout} />
            <OpenPublicaSummarySection copy={data.openpublica} mainSource={data.summary?.source} />
          </div>
        )}

        <DiscussionBreakdown decisions={data.decisions} />

        {/* Financial items */}
        {data.financial_items.length > 0 && (
          <div id="money" className="scroll-mt-4 bg-white rounded-lg shadow-sm p-6 mb-6">
            <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
              <BanknotesIcon className="h-5 w-5 text-[#1d6b5f]" />
              Money discussed
              <span className="text-sm font-normal text-gray-500">({data.financial_items.length})</span>
            </h2>
            <div className="divide-y divide-gray-100">
              {data.financial_items.map((fi) => {
                const isHighlight = !!highlightItem && fi.financial_item_id === highlightItem
                return (
                  <div
                    key={fi.event_financial_item_id}
                    className={`flex items-start gap-4 py-3 ${
                      isHighlight ? '-mx-3 rounded-lg border border-[#e9ddfb] bg-[#f7f2ff] px-3' : ''
                    }`}
                  >
                    <div className="shrink-0 text-right">
                      <div className="text-[15px] font-bold text-[#16201d]">{money(fi.amount)}</div>
                      {fi.amount_type && (
                        <div className="text-[11px] text-gray-500">{fi.amount_type}</div>
                      )}
                    </div>
                    <div className="min-w-0">
                      <p className="text-sm text-gray-700">
                        {fi.event_description || 'Financial item'}
                        {data.video_id && (
                          <EvidenceLink text={fi.event_description || undefined} />
                        )}
                      </p>
                      {isHighlight && (
                        <div className="mt-2 rounded-md border border-[#e9ddfb] bg-[#efe7ff] px-2.5 py-2 text-[11.5px] leading-snug text-[#4f3f80]">
                          {/* #4440: the link that opened this item no longer says why it was picked: the old flag used a
                              default $50,000 limit, not the town's own, so nothing is claimed about the amount. */}
                          <p className="font-semibold text-[#5d46a5]">The item you followed</p>
                        </div>
                      )}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* State bills its records name by number (#1072) */}
        <BillsMentioned endpoint={`/meeting/${data.event_meeting_id}/bills`} showEmpty />

        {data.decisions.length === 0 && data.financial_items.length === 0 && !data.video_id && (
          <div className="rounded-lg border border-dashed border-gray-200 bg-white p-8 text-center text-sm text-gray-500">
            No decisions or financial items were recorded for this meeting.
          </div>
        )}

        {/* #4210, #4252: a meeting still ahead leads with the calendar; a past one with an official of the place. */}
        <RecordActions
          kind="meeting"
          placeName={data.jurisdiction_name}
          jurisdictionType={data.jurisdiction_type}
          stateCode={data.state_code}
          meeting={{ date: data.meeting_date, title: null, bodyName: data.body_name, url: typeof window === 'undefined' ? null : `${window.location.origin}/meetings/${data.event_meeting_id}` }}
        />

        {data.jurisdiction_id && townName && <MoreMeetings placeId={data.jurisdiction_id} placeName={townName} meetingId={data.event_meeting_id} />}

        {/* The same "how this summary was made" drill-down as the decision page (#798, #1099). */}
        <AnalysisProvenance provenance={data.provenance} />
        <p className="mt-4 text-xs text-gray-600">{NEUTRAL_LINE}</p>
      </div>
    </div>
  )

  return (
    <MeetingVideoProvider videoId={data.video_id} caption={title} startAt={startAt}>
      {content}
    </MeetingVideoProvider>
  )
}

export default function MeetingDetail() {
  return (
    <DocumentViewerProvider>
      <MeetingDetailBody />
    </DocumentViewerProvider>
  )
}
