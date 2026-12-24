import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReadCounts } from '../../api/questionReadings'
import { MEETING_TOPICS } from '../../utils/meetingTopics'
import MeetingFigures from './MeetingFigures'
import MeetingTopicsGroup from './MeetingTopicsGroup'

// Test fixture only: small made-up counts, never served.
const totals = { meetings_read: 10, public_for: 1, public_against: 4, public_both: 2, votes_passed: 3, votes_failed: 0 } as ReadCounts

const has = (html: string, label: string, value: string) => expect(html).toContain(`>${label}</dt><dd class="text-xl font-semibold tabular-nums text-slate-900">${value}</dd>`)

describe('MeetingFigures (#5286)', () => {
  it('shows meetings, sides and votes for one question', () => {
    const html = renderToStaticMarkup(<MeetingFigures cameUp={25} totals={totals} oneQuestion />)
    has(html, 'came up', '25')
    has(html, 'spoke for', '1')
    has(html, 'spoke against', '4')
    has(html, 'spoke both ways', '2')
    has(html, 'no side taken', '3')
    has(html, 'passed', '3')
    has(html, 'failed', '0')
  })

  it('gives no for or against across all questions', () => {
    has(renderToStaticMarkup(<MeetingFigures cameUp={25} totals={totals} oneQuestion={false} />), 'spoke for', '—')
  })

  it('shows a dash, not zero, when nothing is loaded', () => {
    const html = renderToStaticMarkup(<MeetingFigures cameUp={null} totals={null} oneQuestion />)
    has(html, 'came up', '—')
    has(html, 'passed', '—')
  })

  it('lists every topic with questions in the panel group', () => {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MeetingTopicsGroup topic="data-centers" question={null} onPick={() => {}} />
      </QueryClientProvider>,
    )
    for (const t of MEETING_TOPICS) expect(html).toContain(t.label)
  })
})
