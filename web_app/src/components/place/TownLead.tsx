// The front page's lead (owner, 2026-12-26): the town's latest decision with its recording and vote, and a side column
// of other decisions. Everything is read from the meeting list; a field the record lacks says so or isn't drawn.
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import type { LeadDecision, MeetingCard } from '../../api/meetings'
import type { PlaceIdentity } from '../../api/places'
import { outcomeLabel } from '../../utils/decisionOutcome'
import { leadStories } from '../../utils/townLead'
import FollowTargetButton from '../FollowTargetButton'
import { AiSummaryLabel } from '../HeadlineSummary'
import MeetingThumbnail from '../MeetingThumbnail'

const YT_ID = /^[A-Za-z0-9_-]{11}$/
const serif = { fontFamily: 'Merriweather, Georgia, serif' }
const longDate = (iso: string | null) =>
  iso ? new Date(`${iso}T00:00:00`).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' }) : null

function VoteBox({ decision }: { decision: LeadDecision }) {
  const outcome = outcomeLabel(decision.outcome)
  const { yes, no } = decision
  const counted = yes != null && no != null && yes + no > 0
  return (
    <div className="mt-4 border-2 border-gray-900 p-3" data-testid="town-lead-vote">
      <p className="text-sm font-bold text-gray-900">The vote</p>
      {outcome && <p className="text-lg font-bold text-gray-900">{outcome}</p>}
      <p className="text-sm text-gray-700">{counted ? `${yes} yes, ${no} no` : 'No vote count on record'}</p>
      {decision.event_decision_id && (
        <Link to={`/decisions/${encodeURIComponent(decision.event_decision_id)}`} className="mt-1 inline-block text-sm font-semibold text-teal-800 underline">
          Read the decision record
        </Link>
      )}
    </div>
  )
}

export default function TownLead({ meetings, place, taxCard }: { meetings: MeetingCard[]; place: PlaceIdentity; taxCard: ReactNode }) {
  const { lead, more, moreTitle } = leadStories(meetings)
  if (!lead) return null
  const decision = lead.lead_decision!
  const url = lead.meeting_id != null ? `/meetings/${lead.meeting_id}` : null
  const video = lead.video_id && YT_ID.test(lead.video_id) ? lead.video_id : null
  const dateline = [lead.body_type_label, longDate(lead.date)].filter(Boolean).join(' · ')
  const summary = lead.meeting_summary?.trim()
  return (
    <div className="mb-10 grid gap-8 border-b-4 border-double border-gray-900 pb-8 lg:grid-cols-[2fr_1fr]" data-testid="town-lead">
      <article aria-labelledby="town-lead-h">
        <p className="text-sm font-semibold text-gray-600">Latest decision{dateline && ` · ${dateline}`}</p>
        <h2 id="town-lead-h" className="mt-1 text-3xl font-bold leading-tight text-gray-900" style={serif}>
          {url ? <Link to={url} className="hover:underline">{decision.decision_headline}</Link> : decision.decision_headline}
        </h2>
        {video && url && (
          <Link to={url} aria-label={`Watch the meeting: ${decision.decision_headline}`} className="mt-4 block">
            <MeetingThumbnail videoId={video} alt={decision.decision_headline} place={place.name} date={lead.date} />
          </Link>
        )}
        <div className="sm:grid sm:grid-cols-[1fr_14rem] sm:items-start sm:gap-6">
          {summary ? (
            <div className="mt-4">
              <p className="text-xs font-semibold text-gray-600">About the whole meeting</p>
              <AiSummaryLabel />
              <p className="mt-1 text-gray-800" style={serif}>{summary}</p>
            </div>
          ) : (
            <p className="mt-4 text-gray-600">No summary of this meeting yet.</p>
          )}
          <VoteBox decision={decision} />
        </div>
      </article>
      <aside className="space-y-6 lg:border-l lg:border-gray-300 lg:pl-6" aria-label={`More about ${place.name}`}>
        {more.length > 0 && (
          <section aria-labelledby="town-more-h">
            <h2 id="town-more-h" className="border-b-2 border-gray-900 pb-1 text-lg font-bold text-gray-900">
              {moreTitle}
            </h2>
            <ul className="divide-y divide-gray-200">
              {more.map((m) => (
                <li key={m.meeting_id} className="py-3">
                  <Link to={`/meetings/${m.meeting_id}`} className="font-semibold leading-snug text-gray-900 hover:underline" style={serif}>
                    {m.lead_decision!.decision_headline}
                  </Link>
                  <p className="text-sm text-gray-600">{[outcomeLabel(m.lead_decision!.outcome), longDate(m.date)].filter(Boolean).join(' · ')}</p>
                </li>
              ))}
            </ul>
          </section>
        )}
        {taxCard}
        <div>
          <p className="mb-2 font-bold text-gray-900">Follow {place.name}</p>
          <FollowTargetButton targetType="place" targetId={place.jurisdiction_id} name={place.name} stateCode={place.state_code} showCount={false} />
        </div>
      </aside>
    </div>
  )
}
