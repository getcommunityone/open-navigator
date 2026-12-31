import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import MeetingDetail from './MeetingDetail'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
// The player draws whatever the page puts under the video, so the test can see where the summary lands.
vi.mock('../components/MeetingPlayer', () => ({
  default: ({
    summary,
    transcriptKind,
    meetingId,
    link,
  }: {
    summary?: ReactNode
    transcriptKind?: string
    meetingId?: number
    link?: { hash: string }
  }) => (
    <div data-testid="player" data-transcript-kind={transcriptKind} data-meeting-id={meetingId} data-link={link?.hash}>
      <div data-testid="video" />
      {summary}
    </div>
  ),
}))
vi.mock('../components/OpenPublicaPanel', () => ({ default: () => null }))
// The PDF viewer loads pdf.js, which needs a newer Node than CI's; the page only needs it on a click.
vi.mock('../components/DocumentViewer', () => ({ default: () => null }))

// Shaped like GET /api/meeting/4292 on the local warehouse: a summary, a headline and no decisions (#3114 review).
const BASE = {
  event_meeting_id: 4292,
  body_name: 'City Council',
  jurisdiction_name: 'Example City',
  state: 'Alabama',
  state_code: 'AL',
  meeting_date: '2026-05-01',
  video_id: 'abcdefghijk',
  documents: [],
  decisions: [],
  financial_items: [],
  headline_title: 'Council weighs the parks levy',
  headline_summary: 'Members discussed a parks levy and a road contract.',
  headline_decisions: [{ headline: 'Road contract', outcome: 'approved' }],
  headline_source: 'ai_headline' as const,
}
const SUMMARY = {
  text: 'The council heard the parks levy and approved the road contract.',
  source: 'event_meeting' as const,
  model: 'gemini-2.5-flash-lite',
  made_at: '2026-05-27T22:01:18',
}

function render(data: object, hash = '') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['meeting', '4292'], data)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/meetings/4292${hash}`]}>
        <Routes>
          <Route path="/meetings/:id" element={<MeetingDetail />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const count = (html: string, needle: string) => html.split(needle).length - 1

describe('MeetingDetail shows exactly one summary, under the video (#3090, #3114 review)', () => {
  it('a meeting with both a summary and an AI headline shows only the summary', () => {
    const html = render({ ...BASE, summary: SUMMARY })
    expect(count(html, 'data-testid="meeting-summary"')).toBe(1)
    expect(html).toContain(SUMMARY.text)
    expect(html).not.toContain(BASE.headline_title)
    expect(html).not.toContain(BASE.headline_summary)
    expect(html).not.toContain('data-testid="headline-summary"')
    // Nothing summary-like sits above the video.
    expect(html.indexOf('data-testid="video"')).toBeLessThan(html.indexOf('data-testid="meeting-summary"'))
  })

  it('a meeting with only an AI headline shows it in the Summary section under the video', () => {
    const html = render({ ...BASE, summary: null })
    expect(count(html, 'data-testid="meeting-summary"')).toBe(1)
    expect(html).not.toContain('data-testid="headline-summary"')
    expect(html).toContain('data-summary-source="ai_headline"')
    expect(count(html, BASE.headline_title)).toBe(1)
    expect(html).toContain('Road contract')
    expect(html).not.toContain('No summary yet')
    expect(html.indexOf('data-testid="video"')).toBeLessThan(html.indexOf(BASE.headline_title))
  })

  it('a meeting with analysed decisions keeps the headline off, as before (#1846)', () => {
    const html = render({
      ...BASE,
      summary: null,
      decisions: [{ event_decision_id: 'd1', headline: 'Approved the budget', outcome: 'approved' }],
    })
    expect(html).not.toContain(BASE.headline_title)
    expect(html).toContain('No summary yet')
  })

  it('passes the transcript kind and the meeting to the player, so read meetings show speaker turns (#3090 part 2)', () => {
    const turns = render({ ...BASE, summary: { ...SUMMARY, source: 'claude_pass2' }, transcript_kind: 'speaker_turns' })
    expect(turns).toContain('data-transcript-kind="speaker_turns"')
    expect(turns).toContain('data-meeting-id="4292"')
    expect(turns).toContain('data-summary-source="claude_pass2"')
    const captions = render({ ...BASE, summary: SUMMARY, transcript_kind: 'captions' })
    expect(captions).toContain('data-transcript-kind="captions"')
  })
})

describe('MeetingDetail shows the meeting’s agenda and minutes (#5714)', () => {
  // Test fixtures, not records.
  const FILED = [
    { document_type: 'agenda', document_url: 'https://example.gov/a.pdf', doc_date: '2026-05-01' },
    { document_type: 'other', document_url: 'https://example.gov/o.pdf' },
  ]

  it('asks for the files of its recording, in the top card', () => {
    const html = render({ ...BASE, summary: SUMMARY })
    expect(count(html, 'data-testid="official-documents"')).toBe(1)
    expect(html).toContain('data-testid="official-documents-loading"')
    expect(html.indexOf('data-testid="official-documents"')).toBeLessThan(html.indexOf('data-testid="player"'))
    expect(html).not.toContain('Minutes not yet published')
  })

  it('shows the files filed with a meeting that has no recording, and says so when there are none', () => {
    const html = render({ ...BASE, video_id: null, summary: SUMMARY, documents: FILED })
    expect(html).toContain('Read the agenda')
    expect(count(html, 'data-testid="official-document"')).toBe(1)
    expect(render({ ...BASE, video_id: null, summary: SUMMARY })).toContain('We don’t have an agenda or minutes for this meeting.')
  })
})

describe('MeetingDetail hands its address to the player (#5678)', () => {
  it('so a link to the summary or the transcript opens that tab beside the video', () => {
    expect(render({ ...BASE, summary: SUMMARY }, '#transcript')).toContain('data-link="#transcript"')
    expect(render({ ...BASE, summary: SUMMARY })).toContain('data-link=""')
  })
})

describe('MeetingDetail opens with the record top (#5569)', () => {
  const DECISIONS = [
    { event_decision_id: 'd1', headline: 'Road contract', outcome: 'Approved', primary_theme: 'Roads', vote_yes: 4, vote_no: 1 },
    { event_decision_id: 'd2', headline: 'Fence request', outcome: 'Denied', primary_theme: 'Zoning', vote_yes: null, vote_no: null },
    { event_decision_id: 'd3', headline: 'Bridge repair', outcome: 'Approved', primary_theme: 'Roads', vote_yes: 0, vote_no: 0 },
  ]
  const FULL = {
    ...BASE,
    summary: SUMMARY,
    decisions: DECISIONS,
    jurisdiction_id: 'example_0100000',
    jurisdiction_place_name: 'Example City',
    financial_items: [{ event_financial_item_id: 'f1', financial_item_id: 'x', event_description: 'Road contract', amount: 5, amount_type: 'contract' }],
    provenance: { model: 'gemini-test' },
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
      'data-testid="record-tally"',
      'data-testid="record-watch"',
      'data-testid="record-save"',
      'data-testid="record-share"',
      'data-testid="record-follow"',
      'Agenda and minutes',
      'data-testid="record-source"',
      'data-testid="on-this-page"',
      'Decisions at this meeting',
      'data-testid="player"',
      'data-testid="meeting-summary"',
      'data-testid="discussion-breakdown"',
      'Money discussed',
      'data-testid="analysis-provenance"',
      'For information and research only',
    ]
    const at = parts.map((p) => html.indexOf(p))
    expect(parts.filter((_, i) => at[i] < 0)).toEqual([])
    expect(at).toEqual([...at].sort((a, b) => a - b))
  })

  it('names the meeting, counts its decisions by result, and gives each its own', () => {
    const html = render(FULL)
    expect(html).toMatch(/<h1[^>]*>City Council, May 1, 2026<\/h1>/)
    expect(html).toContain('3 decisions: 2 approved, 1 denied')
    expect(html).toContain('data-testid="record-topic">Roads<')
    for (const d of DECISIONS) expect(html).toContain(`href="/decisions/${d.event_decision_id}"`)
    expect(html).toContain('4–1 vote')
    // No count on record, and a 0–0 count, are never drawn as a vote.
    expect(count(html, 'No vote count recorded')).toBe(2)
    expect(html).not.toContain('0–0')
  })

  it('says so when it holds no decision, and never fills one in', () => {
    const html = render({ ...BASE, summary: SUMMARY })
    expect(html).toContain('No decisions on record from this meeting')
    expect(html).not.toContain('Decisions at this meeting')
  })
})

describe('MeetingDetail lists everything the meeting decided (#5821)', () => {
  const DEBATED = { event_decision_id: 'd1', headline: 'Rental request fails', outcome: 'Denied (petition fails)', vote_yes: 3, vote_no: 2 }
  const OTHER = [
    { action_id: 'a1', title: 'ZBA-113-26: a rental', outcome: 'Approved', vote_yes: 5, vote_no: 0, source: 'openpublica' as const },
    { action_id: 'a2', title: 'ZBA-116-26: a repair shop', outcome: 'Approved', vote_text: 'Unanimous', source: 'openpublica' as const },
  ]
  const OP = { meeting_id: 'op1', openpublica_url: 'https://example.org/op1', summary: null, topics: [] }

  it('counts the same rows in the top line and the heading, and credits Open Publica', () => {
    const html = render({ ...BASE, has_agenda: true, decisions: [DEBATED], other_actions: OTHER, openpublica: OP })
    expect(html).toContain('3 decisions: 2 approved, 1 denied')
    expect(html).toContain('(3)')
    expect(html).toContain('Also decided')
    expect(html).toContain('3–2 vote')
    expect(html).toContain('5–0 vote')
    expect(html).toContain('Unanimous')
    expect(html).toContain('Open Publica’s summary')
    expect(html).toContain('href="#agenda"')
    expect(html).toContain('id="agenda"')
  })

  it('a meeting with no debated decision still lists what it decided', () => {
    const html = render({ ...BASE, other_actions: OTHER.map((a) => ({ ...a, source: 'recording' as const })) })
    expect(html).toContain('2 decisions: 2 approved')
    expect(html).not.toContain('Also decided')
    expect(html).not.toContain('Open Publica’s summary')
    expect(html).not.toContain('No decisions on record')
  })
})
