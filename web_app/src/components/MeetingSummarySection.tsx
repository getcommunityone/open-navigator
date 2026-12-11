import HowCalculated from './stance/HowCalculated'
import OpenPublicaSummary from './OpenPublicaSummary'

/**
 * The one summary a meeting page shows, directly under the video and above the transcript (#3090).
 *
 * The API picks it (GET /api/meeting/{id} `summary`): Claude's checked reading of the meeting (`claude_pass2`, #3076,
 * part 2), else our AI summary of the recording (`event_meeting`), else Open Publica's (`openpublica`). The ⓘ says
 * where it came from, by which model and when, only as far as the source recorded it. With none: "No summary yet".
 * Nothing is invented.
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

export default function MeetingSummarySection({ summary }: { summary: MeetingSummaryData | null | undefined }) {
  const text = summary?.text?.trim()
  return (
    <section className="mt-5" data-testid="meeting-summary" aria-labelledby="meeting-summary-heading">
      <h3 id="meeting-summary-heading" className="mb-2 flex items-center gap-1.5 text-sm font-semibold text-gray-900">
        Summary
        {summary && text && <HowCalculated caption={{ method: summaryHowLines(summary).join(' '), basis: null }} />}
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
      ) : (
        <p className="text-sm text-gray-500" data-testid="no-summary">
          No summary yet.
        </p>
      )}
    </section>
  )
}
