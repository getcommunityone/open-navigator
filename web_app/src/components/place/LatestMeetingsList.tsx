// A town's latest meetings as a plain list (#5402): the day, the meeting, its key decision and what we hold for it. A row
// with a page of ours opens it from anywhere on the row; a source site is always a link of its own (#4912).
import { Link } from 'react-router-dom'
import type { MeetingCard } from '../../api/meetings'
import type { PlaceIdentity } from '../../api/places'
import { OUTCOME_CHIP, outcomeLabel, outcomeTone } from '../../utils/decisionOutcome'
import { latestMeetingRows } from '../../utils/latestMeetingRows'
import { plainDecisionTitle } from '../../utils/plainDecisionTitle'
import { townPath } from '../../utils/townPaths'
import { NOT_ANALYZED, isPlatformMeeting, meetingHref, platformTitle, recordsLink } from '../../utils/whatsNewCard'
import DateBadge from '../DateBadge'
import AgendaItems from './AgendaItems'
import { SUMMARY_LABEL, SUMMARY_TOOLTIP, pickHeadline } from '../HeadlineSummary'

/** Rows on a phone, where the page is long; the rest are one tap away in All meetings (#5595). */
const ON_PHONE = 3

export default function LatestMeetingsList({ meetings, place, skip = [] }: {
  meetings: MeetingCard[]
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  /** Meetings the page already shows on their own cards. They are matched before they are left out, so their records don't
   *  turn up as a meeting of their own. */
  skip?: readonly MeetingCard[]
}) {
  const rows = latestMeetingRows(meetings, meetings.length, place.name).filter((r) => !skip.includes(r.meeting)).slice(0, 5)
  if (rows.length === 0) return null
  return (
    <section aria-labelledby="town-latest-meetings" data-testid="town-latest-meetings">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="town-latest-meetings" className="text-xl font-bold text-gray-900">
          {skip.length > 0 ? 'Other' : 'Latest'} meetings in {place.name}
        </h2>
        <Link to={townPath(place.jurisdiction_id, 'meetings')} className="inline-flex min-h-[44px] items-center font-semibold text-teal-800 hover:underline sm:min-h-0">
          All meetings →
        </Link>
      </div>
      <ul className="mt-3 divide-y divide-gray-200 rounded-xl border border-gray-200 bg-white">
        {rows.map(({ meeting: m, records }, i) => {
          const platform = isPlatformMeeting(m)
          const analyzed = m.analyzed !== false
          const href = meetingHref(m)
          // A file's name isn't a meeting's: "Agenda" is said once, under the name (#5777).
          const name = platform ? platformTitle(m) : (m.title || m.record_label || 'Meeting').trim()
          const light = analyzed || platform ? null : pickHeadline(false, m)
          const facts: string[] = []
          if (platform) facts.push(m.record_label || 'Meeting records')
          else if (analyzed) {
            if (m.decision_count > 0) facts.push(`${m.decision_count.toLocaleString('en-US')} ${m.decision_count === 1 ? 'decision' : 'decisions'} recorded`)
          } else facts.push(light ? SUMMARY_LABEL : NOT_ANALYZED)
          const ownPage = Boolean(href && !/^https?:\/\//.test(href))
          // The government's records: this row's own link for a records-only meeting, or the records listed apart from it.
          // Never our own page: a Vimeo meeting plays there, so its records are its agenda or minutes (#5915).
          const recordsHref = recordsLink(records) ?? (platform ? recordsLink(m) : null)
          const lead = analyzed && !platform ? m.lead_decision : null
          const chip = lead ? outcomeLabel(lead.outcome) : null
          return (
            <li
              key={m.meeting_id ?? m.platform_meeting_id ?? m.video_id ?? `${m.date}-${name}`}
              className={`relative flex gap-3 px-3 py-3 sm:gap-4 sm:px-4 ${i >= ON_PHONE ? 'max-sm:hidden' : ''} ${ownPage ? 'transition-colors hover:bg-teal-50/60' : ''}`}
            >
              <DateBadge date={m.date} />
              <div className="min-w-0 flex-1">
                <h3 className="text-[15px] font-semibold leading-snug text-gray-900">
                  {ownPage && href ? (
                    <Link to={href} className="after:absolute after:inset-0 hover:text-teal-800 hover:underline">
                      {name}
                    </Link>
                  ) : (
                    name
                  )}
                </h3>
                {lead?.decision_headline && (
                  <p className="mt-1 flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm text-gray-800" data-testid="latest-meeting-decision">
                    <span className="text-xs font-semibold text-gray-600">Key decision:</span>
                    <span className="line-clamp-2 min-w-0">{plainDecisionTitle(lead.decision_headline, null)}</span>
                    {chip && (
                      <span className={`inline-flex shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${OUTCOME_CHIP[outcomeTone(lead.outcome)]}`}>
                        {chip}
                      </span>
                    )}
                  </p>
                )}
                {platform && <AgendaItems items={m.agenda_items} />}
                {light && <p className="mt-0.5 line-clamp-2 text-sm text-gray-700" title={SUMMARY_TOOLTIP}>{light.title}</p>}
                {(facts.length > 0 || recordsHref) && (
                  <p className="mt-1 flex flex-wrap gap-x-3 text-xs text-gray-600">
                    {facts.length > 0 && <span>{facts.join(' · ')}</span>}
                    {recordsHref && (
                      <a href={recordsHref} target="_blank" rel="noopener noreferrer" className="relative z-10 font-semibold text-teal-800 underline underline-offset-2 max-sm:after:absolute max-sm:after:-inset-x-2 max-sm:after:-inset-y-3.5 max-sm:after:content-['']">
                        View the records
                      </a>
                    )}
                  </p>
                )}
              </div>
              {ownPage && (
                <span className="shrink-0 self-center text-sm font-semibold text-teal-800" aria-hidden="true">
                  <span className="hidden sm:inline">Open </span>→
                </span>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
