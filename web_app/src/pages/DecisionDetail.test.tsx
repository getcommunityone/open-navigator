import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import DecisionDetail, { VoteResult, isNoActionOutcome } from './DecisionDetail'
import { NEUTRAL_LINE } from '../utils/neutralLine'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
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

/** The page as it is read, without its tags. */
const words = (html: string) => html.split(/<[^>]*>/).join('')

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

describe('the outcome (release review rc.1)', () => {
  it('is always on the page, and says when none was recorded', () => {
    expect(words(render({ ...BASE, outcome: 'Approved' }))).toContain('Outcome: Approved')
    expect(words(render({ ...BASE, outcome: null }))).toContain('Outcome: not recorded')
    expect(words(render({ ...BASE, outcome: '  ' }))).toContain('Outcome: not recorded')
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
  it('puts the headline, outcome and Watch button before the decision, and the notes after it', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: SB, meeting_video_id: 'vid1' })
    const order = [
      '<h1',
      'Outcome: ',
      'Watch the full recording',
      'data-testid="decision-statement"',
      'No agenda',
      'data-testid="ai-notice"',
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

  // Owner, 2026-12-30 (#5671): Details is enough.
  it('does not say an AI wrote it, and keeps the Details button that says how it was written', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: SB, meeting_video_id: 'vid1' })
    expect(html).not.toContain('Written by an AI')
    expect(html).toMatch(/aria-expanded="false"[^>]*>Details/)
  })

  it('puts the decision before the AI notice when there are no takeaways', () => {
    const html = render({ ...BASE, outcome: 'Approved', smart_brevity: null })
    expect(html).toContain('The decision')
    expect(html.indexOf(BASE.decision_statement)).toBeLessThan(html.indexOf('data-testid="ai-notice"'))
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

describe('DecisionDetail opens with the record top (#5569)', () => {
  const FULL = {
    ...BASE,
    outcome: 'Denied',
    primary_theme: 'Zoning',
    vote_tally: { yes: 0, no: 7 },
    event_meeting_id: 82,
    jurisdiction_id: 'hancock_13141',
    jurisdiction_place_name: 'Hancock County',
    meeting_video_id: 'abcdefghijk',
    smart_brevity: { one_big_thing: 'A big thing.' },
    competing_views: { dominant_view: { view_label: 'Wait for a study', problem_diagnosis: 'Too little is known.' }, counter_views: [{ view_label: 'Decide now', problem_diagnosis: 'It has waited a year.' }] },
    human_element: { emotional_tone: 'Calm' },
    meeting_record: [{ doc_kind: 'minutes', motions: [{ text: 'Motion to deny' }] }],
  }

  it('lists every part of the page in order: the new top first, all that was there before further down', () => {
    const html = render(FULL)
    const parts = [
      'data-testid="record-trail"',
      'data-testid="record-top"',
      'data-testid="record-picture"',
      'Public meeting',
      'data-testid="record-topic"',
      '<h1',
      'data-testid="record-town"',
      'data-testid="record-meeting"',
      'data-testid="outcome-chip"',
      'data-testid="record-vote"',
      'data-testid="record-watch"',
      'data-testid="record-save"',
      'data-testid="record-share"',
      'data-testid="record-follow"',
      'data-testid="decision-statement"',
      'data-testid="record-source"',
      'data-testid="decision-notes"',
      'data-testid="ai-notice"',
      'data-neutral-line',
      'data-testid="also-decided"',
      'Key Takeaways',
      'The vote</h2>',
      'Where they disagreed',
      'Official record',
      'Human Element',
      'Watch &amp; verify',
    ]
    const at = parts.map((p) => html.indexOf(p))
    expect(parts.filter((_, i) => at[i] < 0)).toEqual([])
    expect(at).toEqual([...at].sort((a, b) => a - b))
  })

  it('opens the town and the meeting on our own pages, and shares this page', () => {
    const html = render(FULL)
    expect(html).toMatch(/<a[^>]*data-testid="record-town"[^>]*href="\/jurisdiction\/hancock_13141"[^>]*>Hancock County, Georgia<\/a>/)
    expect(html).toMatch(/<a[^>]*data-testid="record-meeting"[^>]*href="\/meetings\/82"[^>]*>Planning Committee, May 18, 2026<\/a>/)
    expect(html).toContain('0–7 vote')
    expect(html).toContain('Turns on its weekly email')
  })

  it('says the same result in the vote section as at the top', () => {
    const vote = (votes: [string, number][], outcome: string) => words(renderToStaticMarkup(<VoteResult votes={votes} outcome={outcome} />))
    // A motion to deny that carried 5–0, and an item put off by a vote: neither "passed".
    expect(vote([['yes', 5], ['no', 0]], 'Denied')).toContain('Outcome: Denied')
    expect(vote([['yes', 6], ['no', 1]], 'Tabled')).toContain('Outcome: Tabled')
    expect(render({ ...FULL, vote_tally: { yes: 5, no: 0 } })).not.toMatch(/>\s*(Passed|Failed)\s*</)
  })

  it('never draws a side the record leaves out as 0, and shows no vote where none was counted', () => {
    const oneSide = words(render({ ...FULL, vote_tally: { yes: 8, no: null } }))
    expect(oneSide).toContain('8 yes votes recorded')
    expect(oneSide).toContain('The record doesn’t say how many voted no.')
    expect(oneSide).not.toMatch(/0No|vote was unanimous/)
    expect(words(render({ ...FULL, vote_tally: { yes: 8, no: 0 } }))).toContain('The vote was unanimous, but')
    const none = render({ ...FULL, vote_tally: { yes: 0, no: 0 } })
    expect(none).toContain('No vote count recorded')
    expect(none).not.toContain('data-testid="vote-result"')
  })

  it('says it is loading the meeting’s other decisions until they arrive', () => {
    expect(render(FULL)).toMatch(/data-testid="also-decided"[\s\S]*?aria-busy="true"/)
  })

  it('gives a town we can’t vouch for as plain words, with no Follow', () => {
    const html = render({ ...FULL, jurisdiction_id: null, jurisdiction_place_name: null })
    expect(html).toMatch(/<span data-testid="record-town">Hancock County, Georgia<\/span>/)
    expect(html).not.toContain('data-testid="record-follow"')
  })

  it('quotes the words at the moment only where we hold a clip of the decision', () => {
    const talk = Array.from({ length: 60 }, (_, i) => ({
      start: i * 10,
      text: i === 30 ? 'the committee heard a report on data center rules and voted to deny it today' : 'thank you for coming',
    }))
    const held = render({ ...FULL, clip_start_seconds: 300 }, talk)
    expect(held).toContain('data-testid="record-words"')
    expect(held).toContain('What was said at 5:00')
    expect(held).toContain('Watch from 5:00')
    expect(held).toContain('t=300s')
    expect(render({ ...FULL, clip_start_seconds: null }, talk)).not.toContain('data-testid="record-words"')
    // A clip that starts where something else is said is not used at all.
    const wrong = render({ ...FULL, clip_start_seconds: 100 }, talk.map((c) => ({ ...c, text: 'thank you for coming' })))
    expect(wrong).toContain('Watch the full recording')
    expect(wrong).not.toContain('data-testid="record-words"')
  })
})
