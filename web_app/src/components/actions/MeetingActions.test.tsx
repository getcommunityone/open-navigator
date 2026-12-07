import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { UpcomingItem } from '../../api/topicUpcoming'
import { meetingActionEvents } from '../../utils/meetingActionEvents'
import MeetingActions from './MeetingActions'

const item: UpcomingItem = {
  upcoming_id: 'up_1',
  kind: 'hearing',
  match_basis: 'official_notice',
  date: '2026-12-15',
  time: null,
  jurisdiction_name: 'Savannah',
  state_code: 'GA',
  state: 'Georgia',
  body_name: 'Metropolitan Planning Commission',
  title: 'Data center ordinance hearing',
  location: null,
  source_url: 'https://example.gov/notice',
  source_label: 'Official notice',
  matched_text: '',
  prior_meeting_date: null,
  prior_url: null,
  tentative: false,
}
const base = { topic: 'data-centers', state_code: 'GA' }

describe('meetingActionEvents (#2353)', () => {
  const ev = meetingActionEvents(item, 'data-centers')
  it('add to calendar fires the add event for the kind', () => {
    expect(ev.add).toEqual([['add_public_hearing', base]])
  })
  it('opening Send to someone is funnel step 3', () => {
    expect(ev.open).toEqual([['select_content', { ...base, content_type: 'action_open', item_id: 'meeting' }]])
  })
  it('a text fires the share event and send_text; other methods fire the share event only', () => {
    expect(ev.share('text')).toEqual([
      ['share_public_hearing', { ...base, method: 'text', for_someone_else: true }],
      ['send_text', { ...base, content_type: 'public_hearing' }],
    ])
    for (const m of ['copy', 'voice_script', 'native'] as const) {
      expect(ev.share(m)).toEqual([['share_public_hearing', { ...base, method: m, for_someone_else: true }]])
    }
  })
  it('each kind maps to its own pair', () => {
    expect(meetingActionEvents({ ...item, kind: 'meeting' }, 't').add[0]![0]).toBe('add_local_gov_meeting')
    expect(meetingActionEvents({ ...item, kind: 'deadline' }, 't').add[0]![0]).toBe('add_comment_deadline')
    expect(meetingActionEvents({ ...item, kind: 'bill_action' }, 't').add[0]![0]).toBe('add_state_bill_action')
    expect(meetingActionEvents({ ...item, kind: 'event' }, 't').share('copy')[0]![0]).toBe('share_nonprofit_event')
  })
})

describe('MeetingActions markup', () => {
  it('starts closed with the two actions', () => {
    const h = renderToStaticMarkup(<MeetingActions item={item} topic="data-centers" subject="data centers" />)
    expect(h).toContain('Add to calendar')
    expect(h).toContain('Send to someone')
    expect(h.match(/aria-expanded="false"/g)).toHaveLength(2)
    expect(h).not.toContain('sms:')
  })
})
