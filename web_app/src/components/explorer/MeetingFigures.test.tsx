// @vitest-environment jsdom
import { cleanup, render, screen, within } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ReadCounts } from '../../api/questionReadings'
import { MEETING_TOPICS } from '../../utils/meetingTopics'
import MeetingFigures from './MeetingFigures'
import MeetingTopicsGroup from './MeetingTopicsGroup'

vi.mock('../../api/questionReadings', () => ({ fetchQuestionReadings: vi.fn(() => Promise.resolve({ questions: [] })) }))

afterEach(cleanup)

// Test fixture only: small made-up counts, never served.
const totals = { meetings_read: 10, public_for: 1, public_against: 4, public_both: 2, votes_passed: 3, votes_failed: 0 } as ReadCounts

const valueOf = (group: string, label: string) =>
  within(screen.getByRole('region', { name: group })).getByText(label).parentElement!.querySelector('dd')!.textContent

describe('MeetingFigures', () => {
  it('shows meetings, sides and votes for one question', () => {
    render(<MeetingFigures cameUp={25} totals={totals} oneQuestion />)
    expect(valueOf('Meetings', 'came up')).toBe('25')
    expect(valueOf('Public comments (meetings)', 'spoke for')).toBe('1')
    expect(valueOf('Public comments (meetings)', 'spoke against')).toBe('4')
    expect(valueOf('Public comments (meetings)', 'spoke both ways')).toBe('2')
    expect(valueOf('Public comments (meetings)', 'no side taken')).toBe('3')
    expect(valueOf('Votes on agenda items', 'passed')).toBe('3')
    expect(valueOf('Votes on agenda items', 'failed')).toBe('0')
  })

  it('gives no for or against across all questions', () => {
    render(<MeetingFigures cameUp={25} totals={totals} oneQuestion={false} />)
    expect(valueOf('Public comments (meetings)', 'spoke for')).toBe('—')
  })

  it('shows a dash, not zero, when nothing is loaded', () => {
    render(<MeetingFigures cameUp={null} totals={null} oneQuestion />)
    expect(valueOf('Meetings', 'came up')).toBe('—')
    expect(valueOf('Votes on agenda items', 'passed')).toBe('—')
  })
})

describe('MeetingTopicsGroup', () => {
  it('opens to every topic with questions', () => {
    render(
      <QueryClientProvider client={new QueryClient()}>
        <MeetingTopicsGroup topic="data-centers" question={null} onPick={() => {}} />
      </QueryClientProvider>,
    )
    for (const t of MEETING_TOPICS) expect(screen.getByRole('button', { name: t.label })).toBeTruthy()
  })
})
