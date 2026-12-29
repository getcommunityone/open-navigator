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

function render(decision: Record<string, unknown>, transcript?: { start: number; text: string }[]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['decision', ID], decision)
  if (transcript) qc.setQueryData(['meeting-transcript', decision.meeting_video_id], { segments: transcript })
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

  // #5365 (owner, 2026-12-25) replaces the notice-first order of #4569: the decision leads, our notes follow it.
  it('puts the outcome, headline and Watch button before the decision, and the notes after it', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: SB, meeting_video_id: 'vid1' })
    const order = [
      'Outcome: Approved',
      '<h1',
      'Watch the full recording',
      'data-testid="decision-statement"',
      'No agenda',
      'Written by an AI',
      'data-neutral-line',
      'Key Takeaways',
    ].map((s) => html.indexOf(s))
    expect(order).not.toContain(-1)
    expect(order).toEqual([...order].sort((a, b) => a - b))
  })

  // #5367 (owner, 2026-12-25): never start the video at a moment we aren't sure of.
  it('names the time on the Watch button when the item is found, and says "full recording" when it is not', () => {
    const talk = (lines: Record<number, string>) =>
      Array.from({ length: 200 }, (_, i) => ({ start: i * 10, text: lines[i * 10] ?? 'thank you for coming' }))
    const decision = {
      ...BASE,
      headline: 'Street sweeper purchase',
      decision_statement: 'The council bought an Elgin street sweeper, replacing a 2018 model.',
      outcome: 'Approved',
      meeting_video_id: 'vid1',
    }
    const found = render(decision, talk({ 1200: 'next item is the street sweeper purchase, an Elgin replacing the 2018 model' }))
    expect(found).toMatch(/Watch from (19:50|20:00)/)
    expect(found).not.toContain('Watch the full recording')
    expect(render(decision, talk({}))).toContain('Watch the full recording')
    expect(render({ ...decision, meeting_video_id: null })).not.toContain('Watch')
  })

  it('puts the decision before the AI notice when there are no takeaways', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: null })
    expect(html).toContain('The decision')
    expect(html.indexOf(BASE.decision_statement)).toBeLessThan(html.indexOf('Written by an AI'))
    expect(html).not.toContain('Key Takeaways')
  })

  it('shows the decision text once, even when a takeaway repeats it', () => {
    const count = (html: string) => html.split(BASE.decision_statement).length - 1
    expect(count(render({ ...BASE, outcome: 'Approved', smart_brevity: SB }))).toBe(1)
    const repeated = render({ ...BASE, outcome: 'Approved', smart_brevity: { ...SB, one_big_thing: BASE.decision_statement } })
    expect(count(repeated)).toBe(1)
    expect(repeated).toContain('Why it matters')
    const only = render({ ...BASE, outcome: 'Approved', smart_brevity: { one_big_thing: BASE.decision_statement } })
    expect(count(only)).toBe(1)
    expect(only).not.toContain('Key Takeaways')
  })

  it('keeps the AI notice to one line, with the model and record number behind a tap', () => {
    const d = { ...BASE, outcome: 'Approved', smart_brevity: SB, c1_event_id: 'ocd-event/1' }
    const html = render({ ...d, meeting_video_id: 'vid1' })
    expect(html).toMatch(/<button[^>]*>Check the recording<\/button>/)
    expect(html).toContain('Details')
    expect(html).not.toContain('gemini-test')
    expect(html).not.toContain('ocd-event/1')
    // No recording: the words stay, without a link that goes nowhere.
    const noVideo = render(d)
    expect(noVideo).toContain('Check the recording')
    expect(noVideo).not.toMatch(/<button[^>]*>Check the recording<\/button>/)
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

  it('says "What was discussed" for a discussion-only item with no takeaways', () => {
    const html = render({ ...BASE, outcome: 'Information Received', smart_brevity: null })
    expect(html).toContain('What was discussed')
    expect(html).not.toContain('The decision')
  })
})
