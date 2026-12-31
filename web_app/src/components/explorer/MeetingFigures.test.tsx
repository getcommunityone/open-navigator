import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReadCounts } from '../../api/questionReadings'
import { cameUpShare, readShare } from '../../utils/meetingMeasures'
import { MEETING_TOPICS } from '../../utils/meetingTopics'
import MeetingFigures from './MeetingFigures'
import MeetingTopicsGroup from './MeetingTopicsGroup'

// Test fixture only: small made-up counts, never served.
const totals = { meetings_read: 10, public_for: 1, public_against: 4, public_both: 2, votes_passed: 3, votes_failed: 0 } as ReadCounts

const has = (html: string, id: string, value: string) => expect(html).toMatch(new RegExp(`data-measure="${id}"[^>]*><span[^>]*>${value}</span>`))
const figures = (cameUp: number | null, t: ReadCounts | null) => renderToStaticMarkup(<MeetingFigures cameUp={cameUp} totals={t} measure="came_up" onMeasure={() => {}} />)

describe('MeetingFigures (#5286)', () => {
  it('shows meetings, sides and votes', () => {
    const html = figures(25, totals)
    for (const [id, v] of [['came_up', '25'], ['for', '1'], ['against', '4'], ['both', '2'], ['none', '3'], ['passed', '3'], ['failed', '0']]) has(html, id!, v!)
  })

  it('shows a dash, not zero, when nothing is loaded', () => {
    const html = figures(null, null)
    has(html, 'came_up', '—')
    has(html, 'passed', '—')
  })

  it('says in view how many meetings were read and that AI read some, with the full account behind the ⓘ (#5774)', () => {
    const html = figures(25, { ...totals, includes_openpublica: true } as ReadCounts)
    expect(html).toContain('meetings we&#x27;ve read on this topic so far. AI read some of them from summaries.')
    expect(html).toContain('Public comments (meetings): more information')
    expect(html).not.toContain('may have some wrong')
    expect(figures(25, totals)).not.toContain('AI read')
  })

  it('gives no share to a place with too little on record', () => {
    expect(readShare({ ...totals, meetings_read: 4 }, 'against')).toBeNull()
    expect(readShare(totals, 'against')).toEqual({ value: 40, n: 4, of: 10 })
    expect(cameUpShare(3, 19)).toBeNull()
    expect(cameUpShare(2, 100)).toBeNull()
    expect(cameUpShare(5, 100)?.value).toBe(5)
  })

  it('lists every topic as its own category', () => {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MeetingTopicsGroup topic="license-plate-readers" question={null} onPick={() => {}} places={null} onPickPlaces={() => {}} />
      </QueryClientProvider>,
    )
    for (const t of MEETING_TOPICS) expect(html).toContain(t.label)
    expect(html).not.toContain('In a meeting')
    expect(html).toContain('Camera locations')
  })
})
