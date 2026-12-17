import { ArrowTopRightOnSquareIcon } from '@heroicons/react/24/outline'
import HowCalculated from './stance/HowCalculated'
import OpenPublicaSummary from './OpenPublicaSummary'
import ReportMistake, { type MistakeAbout } from './ReportMistake'
import { HeadlineDecisionList, type HeadlineChoice } from './HeadlineSummary'

/**
 * The one summary a meeting page shows, directly under the video and above the transcript (#3090).
 *
 * The API picks it (GET /api/meeting/{id} `summary`): Claude's checked reading of the meeting (`claude_pass2`, #3076,
 * part 2), else our AI summary of the recording (`event_meeting`), else Open Publica's (`openpublica`). The ⓘ says
 * where it came from, by which model and when, only as far as the source recorded it. With none, the meeting's AI
 * headline (#1846, `headline`) fills the same place, so the page never shows two summaries or one above the video;
 * with neither: "No summary yet". Nothing is invented.
 */
export type MeetingSummarySource = 'claude_pass2' | 'event_meeting' | 'openpublica'

export interface MeetingSummaryData {
  text: string
  source: MeetingSummarySource
  model?: string | null
  made_at?: string | null
}

/** "2026-05-27T22:01:18" -> "May 27, 2026"; null when the value isn't a date. */
export function summaryDate(madeAt?: string | null): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(madeAt ?? '')
  if (!m) return null
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])))
  if (Number.isNaN(d.getTime())) return null
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' })
}

/** The ⓘ's plain sentences: where the summary came from, by which model, when. Facts the source didn't record are left out. */
export function summaryHowLines(summary: MeetingSummaryData): string[] {
  const made = summaryDate(summary.made_at)
  const by = summary.model ? ` by ${summary.model}` : ''
  const lines: string[] = []
  if (summary.source === 'openpublica') {
    lines.push("Open Publica's AI summary of the same recording, from openpublica.com.")
  } else if (summary.source === 'claude_pass2') {
    lines.push(`AI summary of the meeting recording${by}, from its full transcript, checked by code against that transcript.`)
  } else {
    lines.push(`AI summary of the meeting recording${by}.`)
  }
  if (made) lines.push(`Made ${made}.`)
  lines.push('A computer wrote it, so it may contain errors. The recording above is the record.')
  return lines
}

/** The ⓘ's plain sentences for the AI headline shown when the meeting has no summary (#1846, #3090). */
export const HEADLINE_HOW_LINES = [
  'AI headline written from part of the meeting transcript, so it may miss items.',
  'A computer wrote it, so it may contain errors. The recording above is the record.',
]

/** Open Publica's copy of the same meeting (#3218), from GET /api/meeting/{id} `openpublica`. */
export interface MeetingOpenPublicaCopy {
  meeting_id: string
  title?: string | null
  meeting_date?: string | null
  summary?: string | null
  topics?: { topic: string; conversation_percentage?: number | null }[]
  openpublica_url: string
}

/** The ⓘ's plain sentences for Open Publica's summary shown under ours (#3218). */
export const OPENPUBLICA_HOW_LINES = [
  "Open Publica's AI summary of the same meeting, from openpublica.com.",
  'We matched their copy to this recording because both transcripts have the same spoken lines, or because they name this recording as their source.',
  'A computer wrote it, so it may contain errors. The recording above is the record.',
]

/**
 * "Summary from OpenPublica" (#3218; owner, 2026-12-11: "include the value add summarization from openpublica"):
 * Open Publica's summary and topics, credited with a link to their page, under our own summary. Renders nothing when
 * they have no summary, or when theirs is already the page's main summary (`mainSource === 'openpublica'`).
 */
export function OpenPublicaSummarySection({
  copy,
  mainSource,
}: {
  copy: MeetingOpenPublicaCopy | null | undefined
  mainSource?: MeetingSummarySource | null
}) {
  const text = copy?.summary?.trim()
  if (!copy || !text || mainSource === 'openpublica') return null
  const topics = (copy.topics ?? []).slice(0, 6)
  return (
    <section className="mt-5" data-testid="openpublica-summary" aria-labelledby="openpublica-summary-heading">
      <h3 id="openpublica-summary-heading" className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-gray-900">
        Summary from OpenPublica
        <HowCalculated caption={{ method: OPENPUBLICA_HOW_LINES.join(' '), basis: null }} />
      </h3>
      <div className="text-sm leading-relaxed text-gray-700" data-summary-source="openpublica">
        <OpenPublicaSummary markdown={text} />
      </div>
      {topics.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-1.5" aria-label="Topics Open Publica found">
          {topics.map((t) => (
            <li key={t.topic} className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-700">
              {t.topic}
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-xs text-gray-500">
        Summary by{' '}
        <a
          href={copy.openpublica_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-0.5 text-teal-700 hover:underline"
        >
          Open Publica
          <ArrowTopRightOnSquareIcon className="h-3 w-3" />
        </a>
        {copy.title ? `, "${copy.title}"` : ''}
        {copy.meeting_date ? `, ${summaryDate(copy.meeting_date) ?? copy.meeting_date}` : ''}.
      </p>
      <ReportMistake about={{ recordType: 'meeting_summary', recordId: `openpublica:${copy.meeting_id}` }} />
    </section>
  )
}

export default function MeetingSummarySection({
  summary,
  headline = null,
  report,
}: {
  summary: MeetingSummaryData | null | undefined
  /** The AI headline (pickHeadline), shown only when there is no summary. */
  headline?: HeadlineChoice | null
  /** The meeting a "Report a mistake" under the summary is about (#4284). */
  report?: Omit<MistakeAbout, 'recordType' | 'chat'>
}) {
  const text = summary?.text?.trim()
  const showHeadline = !(summary && text) && !!headline
  return (
    <section id="summary" className="mt-5 scroll-mt-4" data-testid="meeting-summary" aria-labelledby="meeting-summary-heading">
      <h3 id="meeting-summary-heading" className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-gray-900">
        Summary
        {summary && text && <HowCalculated caption={{ method: summaryHowLines(summary).join(' '), basis: null }} />}
        {showHeadline && <HowCalculated caption={{ method: HEADLINE_HOW_LINES.join(' '), basis: null }} />}
      </h3>
      {summary && text ? (
        summary.source === 'openpublica' ? (
          <div className="text-sm leading-relaxed text-gray-700" data-summary-source="openpublica">
            <OpenPublicaSummary markdown={text} />
          </div>
        ) : (
          <p className="whitespace-pre-line text-sm leading-relaxed text-gray-700" data-summary-source={summary.source}>
            {text}
          </p>
        )
      ) : showHeadline && headline ? (
        <div data-summary-source="ai_headline">
          <p className="text-sm font-semibold text-gray-900">{headline.title}</p>
          <p className="mt-1 text-sm leading-relaxed text-gray-700">{headline.summary}</p>
          <HeadlineDecisionList decisions={headline.decisions} />
        </div>
      ) : (
        <p className="text-sm text-gray-500" data-testid="no-summary">
          No summary yet.
        </p>
      )}
      {report && ((summary && text) || showHeadline) && <ReportMistake about={{ ...report, recordType: 'meeting_summary' }} />}
    </section>
  )
}
