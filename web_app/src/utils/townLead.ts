import type { MeetingCard } from '../api/meetings'
import { isProcedural } from './decisionOutcome'

const MORE = 4

/** The front page's lead and side column, from meetings listed newest first. A vote on minutes or the agenda never leads. */
export function leadStories(meetings: MeetingCard[]): { lead: MeetingCard | null; more: MeetingCard[]; moreTitle: string } {
  const decided = meetings.filter(
    (m) => m.analyzed !== false && m.meeting_id != null && m.lead_decision?.decision_headline && !isProcedural(m.lead_decision.decision_headline),
  )
  const [lead = null, ...rest] = decided
  const more = rest.slice(0, MORE)
  // "council" only when every listed decision is a council's.
  const council = more.every((m) => /council/i.test(m.body_type_label ?? ''))
  return { lead, more, moreTitle: council ? 'More from the council' : 'More decisions' }
}
