import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import DiscussionBreakdown, { breakdownTitle, meetingBreakdown, voteTotals } from './DiscussionBreakdown'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn() } }))

// Test stand-ins, not warehouse figures.
const DECISIONS = [
  { event_decision_id: 'a', headline: 'Rezone a lot', primary_theme: 'Zoning and Land Use', outcome: 'approved' },
  { event_decision_id: 'b', headline: 'Rezone another lot', primary_theme: 'Zoning and Land Use', outcome: 'denied' },
  { event_decision_id: 'c', headline: 'Road contract', primary_theme: 'Transportation', outcome: 'tabled' },
  { event_decision_id: 'd', headline: 'Approve the minutes', primary_theme: 'Governance', outcome: 'approved' },
]

function render(decisions: typeof DECISIONS, votes: Record<string, { yes: number; no: number }> = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  for (const [id, tally] of Object.entries(votes)) qc.setQueryData(['decision-votes', id], { vote_tally: tally })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <DiscussionBreakdown decisions={decisions} />
    </QueryClientProvider>,
  )
}

describe("one meeting's discussion breakdown (#5280)", () => {
  it("counts that meeting's decisions and leaves out the vote on the minutes", () => {
    const b = meetingBreakdown(DECISIONS)
    expect(b.total).toBe(3)
    expect(b.topics.map((t) => [t.label, t.count, t.pct])).toEqual([['Zoning and Land Use', 2, 67], ['Transportation', 1, 33]])
    expect([b.approved, b.denied, b.held, b.other]).toEqual([0 + 1, 1, 1, 0])
  })

  it('says what led, and says nothing led on a tie', () => {
    expect(breakdownTitle(meetingBreakdown(DECISIONS))).toBe('Zoning and Land Use came up most: 2 of 3 decisions at this meeting')
    expect(breakdownTitle(meetingBreakdown(DECISIONS.slice(1, 3)))).toBe('What this meeting decided, by topic')
  })

  it('names the meeting, not the town, and shows votes only when a tally is recorded', () => {
    const none = render(DECISIONS)
    expect(none).toContain('at this meeting')
    expect(none).not.toContain('Votes recorded')
    expect(none).toContain('Votes on the agenda and minutes are left out')
    // One tally of three still loading: no total yet.
    expect(render(DECISIONS, { a: { yes: 5, no: 2 } })).not.toContain('Votes recorded')
    const all = { a: { yes: 5, no: 2 }, b: { yes: 1, no: 4 }, c: { yes: 3, no: 0 } }
    expect(render(DECISIONS, all)).toContain('Votes recorded on 3 of 3 decisions: 9 yes · 6 no')
  })

  it('never reads a missing count as zero', () => {
    expect(voteTotals([{ yes: 5, no: null }, { yes: 4, no: 0 }, undefined])).toEqual({ yes: 4, no: 0, counted: 1 })
  })

  it('never says "Other" came up most', () => {
    const none = DECISIONS.slice(0, 2).map((d) => ({ ...d, primary_theme: '' }))
    expect(breakdownTitle(meetingBreakdown(none))).toBe('What this meeting decided, by topic')
  })

  it('is hidden with fewer than two decisions', () => {
    expect(render(DECISIONS.slice(2))).toBe('')
  })
})
