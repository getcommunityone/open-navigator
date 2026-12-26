import { describe, expect, it } from 'vitest'
import type { MeetingCard } from '../api/meetings'
import { leadStories } from './townLead'

const meeting = (id: number, headline: string | null, body = 'City Council') =>
  ({ meeting_id: id, analyzed: true, body_type_label: body, lead_decision: headline ? { decision_headline: headline } : null }) as MeetingCard

describe('leadStories', () => {
  it('leads with the newest real decision, not a vote on minutes or a meeting without one', () => {
    const { lead, more } = leadStories([meeting(1, null), meeting(2, 'Approve the minutes'), meeting(3, 'Rezoning approved'), meeting(4, 'Budget adopted')])
    expect(lead?.meeting_id).toBe(3)
    expect(more.map((m) => m.meeting_id)).toEqual([4])
  })

  it('has no lead when nothing was decided', () => {
    expect(leadStories([meeting(1, null)]).lead).toBeNull()
  })

  it('says "the council" only when every listed decision is a council one', () => {
    expect(leadStories([meeting(1, 'A'), meeting(2, 'B')]).moreTitle).toBe('More from the council')
    expect(leadStories([meeting(1, 'A'), meeting(2, 'B', 'School Board')]).moreTitle).toBe('More decisions')
  })
})
