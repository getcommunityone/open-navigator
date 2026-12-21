import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import DecisionDetail, { isNoActionOutcome, outcomeChipLabel } from './DecisionDetail'
import { NEUTRAL_LINE } from '../utils/neutralLine'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('../components/MeetingPlayer', () => ({ default: () => <div data-testid="player" /> }))
vi.mock('../components/actions/RecordActions', () => ({ default: () => null }))
vi.mock('../components/ReportMistake', () => ({ default: () => null }))
vi.mock('../components/DecisionPublicComment', () => ({ default: () => null }))
vi.mock('../components/bills/MeetingBillLinks', () => ({ BillsMentioned: () => null }))
// react-pdf's pdfjs needs Promise.withResolvers (Node 22); CI runs Node 20, where the suite failed to load.
vi.mock('../components/DocumentViewer', () => ({ default: () => null }))

const ID = 'abc123'

const BASE = {
  event_decision_id: ID,
  headline: 'Data center rules',
  jurisdiction_name: 'Hancock County',
  state: 'Georgia',
  state_code: 'GA',
  meeting_name: 'Planning Committee',
  meeting_date: '2026-05-18',
  decision_statement: 'The committee heard a report on data center rules.',
  source_ai_model: 'gemini-test',
  vote_tally: null,
}

function render(decision: Record<string, unknown>) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['decision', ID], decision)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/decisions/${ID}`]}>
        <Routes>
          <Route path="/decisions/:id" element={<DecisionDetail />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('outcomeChipLabel (release review rc.1)', () => {
  it('labels the outcome chip, and says when none was recorded', () => {
    expect(outcomeChipLabel('Approved')).toBe('Outcome: Approved')
    expect(outcomeChipLabel(null)).toBe('Outcome: not recorded')
    expect(outcomeChipLabel('')).toBe('Outcome: not recorded')
    expect(outcomeChipLabel('  ')).toBe('Outcome: not recorded')
  })

  it('always draws the chip on the page', () => {
    expect(render({ ...BASE, outcome: 'Approved' })).toContain('Outcome: Approved')
    expect(render({ ...BASE, outcome: null })).toContain('Outcome: not recorded')
  })

  it('shows the neutrality line on the decision page (#4881)', () => {
    expect(render({ ...BASE, outcome: 'Approved' })).toContain(NEUTRAL_LINE)
  })
})

describe('isNoActionOutcome (release review rc.1)', () => {
  it.each([
    'Discussion and Information Gathering',
    'Information Received',
    'Discussed; no action taken',
    'Public Comment Received',
    'Reviewed',
  ])('is true for %s', (o) => {
    expect(isNoActionOutcome(o)).toBe(true)
  })

  it.each(['Approved', 'Tabled', 'Continued Discussion', 'Recommended for Approval', null, ''])(
    'is false for %s',
    (o) => {
      expect(isNoActionOutcome(o)).toBe(false)
    },
  )
})

describe('DecisionDetail page (release review rc.1)', () => {
  const SB = {
    one_big_thing: 'The committee looked at data center rules.',
    why_it_matters: 'Residents near the sites would be affected.',
    whats_next: 'The committee will continue to research best practices.',
  }

  it('puts the AI notice before Key Takeaways', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: SB })
    expect(html).toContain('Written by an AI from the meeting transcript')
    expect(html).not.toContain('AI-extracted summary')
    expect(html.indexOf('Written by an AI')).toBeLessThan(html.indexOf('Key Takeaways'))
  })

  it('puts the AI notice before the Decision card when there are no takeaways', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: null })
    const notice = html.indexOf('Written by an AI')
    expect(notice).toBeGreaterThan(-1)
    expect(notice).toBeLessThan(html.indexOf('>Decision<'))
  })

  it('says "What was discussed" and dates "what was expected next" for a discussion-only item', () => {
    const html = render({ ...BASE, outcome: 'Discussion and Information Gathering', smart_brevity: SB })
    expect(html).toContain('What was discussed')
    expect(html).toContain('What was expected next, as of May 18, 2026')
    expect(html).not.toContain('The decision')
    expect(html).not.toContain('What&#x27;s next')
  })

  it('keeps "The decision" for an item that was acted on', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: SB })
    expect(html).toContain('The decision')
    expect(html).not.toContain('What was discussed')
  })

  it('titles the fallback card "What was discussed" for a discussion-only item', () => {
    const html = render({ ...BASE, outcome: 'Information Received', smart_brevity: null })
    expect(html).toContain('What was discussed')
    expect(html).not.toContain('>Decision<')
  })
})
