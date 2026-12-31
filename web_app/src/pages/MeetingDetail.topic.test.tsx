// A meeting's page by topic and by speaker, and on one topic (#5835). Everything here is a test fixture, not a record.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { SpeakerTurn } from '../components/SpeakerTurnTranscript'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import MeetingDetail from './MeetingDetail'
import OpenPublicaMeeting from './OpenPublicaMeeting'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
vi.mock('react-player/youtube', () => ({ default: () => <div data-testid="video" /> }))
vi.mock('../components/OpenPublicaPanel', () => ({ default: () => null }))
vi.mock('../components/DocumentViewer', () => ({ default: () => null }))
vi.mock('../components/actions/RecordActions', () => ({ default: () => null }))

const TOPICS = [
  { topic: 'Zoning And Land Use', conversation_percentage: 45 },
  { topic: 'Procedural', conversation_percentage: 30 },
  { topic: 'Budget', conversation_percentage: 25 },
]
const DECISIONS = [
  { event_decision_id: 'd1', headline: 'Rezoning of a lot approved', outcome: 'Approved', primary_theme: 'Growth' },
  { event_decision_id: 'd2', headline: 'Road contract', outcome: 'Approved', primary_theme: 'Roads' },
  { event_decision_id: 'd3', headline: 'Fence request', outcome: 'Denied', primary_theme: 'Zoning and Land Use' },
]
const MEETING = {
  event_meeting_id: 7,
  body_name: 'City Council',
  jurisdiction_name: 'Testville',
  state_code: 'AL',
  meeting_date: '2026-05-01',
  video_id: 'abcdefghijk',
  documents: [],
  decisions: DECISIONS,
  financial_items: [],
  transcript_kind: 'speaker_turns',
  openpublica: { meeting_id: 'op1', summary: 'A summary.', topics: TOPICS, openpublica_url: 'https://example.org/op1' },
}
const long = ' and so on'.repeat(30)
const TURNS: SpeakerTurn[] = [
  { turn_id: 'T1', start_seconds: 0, end_seconds: 60, speaker_label: 's1:S1', speaker_role: 'official', speaker_display: 'Sam Smith', text: `We take up the land use plan${long}` },
  { turn_id: 'T2', start_seconds: 60, end_seconds: 80, speaker_label: 's1:S3', speaker_role: 'public', speaker_display: 'Jane D.', text: `I live nearby${long}` },
  { turn_id: 'T3', start_seconds: 80, end_seconds: 100, speaker_label: 's1:S4', speaker_role: 'public', speaker_display: null, text: `The zoning worries me${long}` },
  { turn_id: 'T4', start_seconds: 100, end_seconds: null, speaker_label: 's1:S1', speaker_role: 'official', speaker_display: 'Sam Smith', text: 'We are adjourned.' },
]

const client = () => new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } })
/** What the page reads when the request failed, or while it is on its way. */
function unread(qc: QueryClient, key: readonly unknown[], how: 'failed' | 'loading') {
  qc.removeQueries({ queryKey: key })
  if (how === 'failed') qc.getQueryCache().build(qc, { queryKey: key }).setState({ status: 'error', error: new Error('test'), fetchStatus: 'idle' })
}

function render(search = '', over: object = {}, turns: SpeakerTurn[] = TURNS, before: (qc: QueryClient) => void = () => {}) {
  const qc = client()
  qc.setQueryData(['meeting', '7'], { ...MEETING, ...over })
  qc.setQueryData(['meeting-turns', 7], turns)
  qc.setQueryData(['meeting-transcript', 'abcdefghijk'], {
    video_id: 'abcdefghijk',
    segments: [{ start: 1, text: 'the land' }, { start: 2, text: 'use plan' }, { start: 3, text: 'thank you' }],
  })
  before(qc)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/meetings/7${search}`]}>
        <Routes>
          <Route path="/meetings/:id" element={<MeetingDetail />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
/** The words a reader sees. */
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/&#x27;/g, "'").replace(/\s+/g, ' ')
const part = (html: string, from: string, to: string) => html.slice(html.indexOf(from), html.indexOf(to, html.indexOf(from)))
const pressed = (html: string) => [...html.matchAll(/data-topic="([^"]+)" aria-pressed="true"/g)].map((m) => m[1])

describe('the share of the meeting, near the top of its page (#5835)', () => {
  it('shows topics and speakers before the decisions, each with a title, a key, its source and an ⓘ', () => {
    const html = render()
    expect(html.indexOf('data-testid="meeting-breakdown"')).toBeGreaterThan(html.indexOf('data-testid="on-this-page"'))
    expect(html.indexOf('data-testid="meeting-breakdown"')).toBeLessThan(html.indexOf('Decisions at this meeting'))
    const topics = part(html, 'data-testid="topic-shares"', 'data-testid="speaker-shares"')
    expect(text(topics)).toContain('Zoning and Land Use: 45% of the conversation at this meeting')
    expect(topics).toContain('data-chart-legend')
    expect(topics).toContain('href="https://example.org/op1"')
    expect(topics).toContain('aria-label="How this was calculated"')
    const speakers = part(html, 'data-testid="speaker-shares"', 'Decisions at this meeting')
    expect(text(speakers)).toContain('Officials spoke for 60% of the time, the public for 40%')
    expect(speakers).toContain('data-chart-legend')
    expect(speakers).toContain('aria-label="How this was calculated"')
  })

  it('says on the card how much is left out for privacy, and claims no share of the whole meeting', () => {
    const card = part(render('', {}, TURNS.map((t) => (t.turn_id === 'T1' ? t : { ...t, start_seconds: t.start_seconds + 300, end_seconds: t.end_seconds == null ? null : t.end_seconds + 300 }))), 'data-testid="speaker-shares"', 'Decisions at this meeting')
    expect(text(card)).toContain('Who spoke at this meeting')
    expect(text(card)).toContain('About 5 minutes of the recording is left out for privacy, so these are not shares of the whole meeting.')
    expect(text(card)).not.toContain('of the time')
    expect(render()).not.toContain('data-testid="left-out"')
  })

  it('leaves the speakers out when all of the time is one row, which is always 100%', () => {
    const html = render('', {}, TURNS.filter((t) => t.speaker_display === 'Sam Smith').map((t, i) => ({ ...t, turn_id: `T${i + 1}`, start_seconds: i * 60, end_seconds: i === 0 ? 60 : null })))
    expect(html).toContain('data-testid="topic-shares"')
    expect(html).not.toContain('data-testid="speaker-shares"')
  })
  it('names speakers only as the record serves them, never by a voice’s label', () => {
    const said = text(part(render(), 'data-testid="speaker-shares"', 'Decisions at this meeting'))
    expect(said).toContain('Sam Smith · Official')
    expect(said).toContain('Jane D. · Public speaker')
    expect(said).toContain('Public speakers not named')
    expect(said).not.toMatch(/Speaker \d|S\d/)
  })

  it('makes each topic a button, with none pressed at first', () => {
    const row = part(render(), 'data-testid="topic-tiles"', 'data-chart-legend')
    expect(row.match(/<button/g)).toHaveLength(3)
    expect(row.match(/min-h-\[44px\]/g)).toHaveLength(3)
    expect(row).toContain('45%')
    expect(pressed(render())).toEqual([])
    expect(render()).not.toContain('data-testid="topic-notice"')
  })

  it('shows the 8 largest of 12 topics and a button for the rest, and the topic a link names when it is further down (#5945)', () => {
    const topics = Array.from({ length: 12 }, (_, i) => ({ topic: `Topic ${i + 1}`, conversation_percentage: 20 - i }))
    const over = { openpublica: { ...MEETING.openpublica, topics } }
    const names = (html: string) => [...part(html, 'data-testid="topic-tiles"', 'data-chart-legend').matchAll(/data-topic="([^"]+)"/g)].map((m) => m[1])
    expect(names(render('', over))).toEqual(Array.from({ length: 8 }, (_, i) => `topic ${i + 1}`))
    expect(text(render('', over))).toContain('Show all 12 topics')
    expect(names(render('?topic=Topic%2011', over))).toHaveLength(9)
    expect(pressed(render('?topic=Topic%2011', over))).toEqual(['topic 11'])
    // With the ninth of nine already showing, there is nothing more to open.
    const nine = { openpublica: { ...MEETING.openpublica, topics: topics.slice(0, 9) } }
    expect(text(render('?topic=Topic%209', nine))).not.toContain('Show all 9 topics')
  })

  it('shows neither with no shares and no turns, and one when only one is on record', () => {
    expect(render('', { openpublica: null }, [])).not.toContain('data-testid="meeting-breakdown"')
    const speakersOnly = render('', { openpublica: null })
    expect(speakersOnly).toContain('data-testid="speaker-shares"')
    expect(speakersOnly).not.toContain('data-testid="topic-shares"')
    const topicsOnly = render('', { transcript_kind: 'captions' })
    expect(topicsOnly).toContain('data-testid="topic-shares"')
    expect(topicsOnly).not.toContain('data-testid="speaker-shares"')
  })

  it('holds the speakers’ place while their turns load, and only for a meeting that has turns', () => {
    const loading = (over: object = {}) =>
      render('', over, TURNS, (qc) => {
        unread(qc, ['meeting-turns', 7], 'loading')
        unread(qc, ['meeting-transcript', 'abcdefghijk'], 'loading')
      })
    const card = (html: string) => part(html, 'data-testid="meeting-breakdown"', 'Decisions at this meeting')
    expect(card(loading())).toContain('data-loading')
    expect(card(loading({ openpublica: null }))).toContain('data-loading')
    expect(card(render())).not.toContain('data-loading')
    expect(loading({ openpublica: null, transcript_kind: 'captions' })).not.toContain('data-testid="meeting-breakdown"')
    expect(card(loading({ transcript_kind: 'captions' }))).not.toContain('data-loading')
  })
})

describe('a meeting on one of its topics: ?topic= (#5835)', () => {
  it('keeps the decisions and turns that use the topic’s words, marks the words, and says so', () => {
    const html = render('?topic=zoning-and-land-use')
    expect(pressed(html)).toEqual(['zoning and land use'])
    expect(text(html)).toContain('Showing Zoning and Land Use : 2 decisions and 2 transcript turns that mention “zoning” or “land use”.')
    const decisions = part(html, 'data-testid="decisions-on-topic"', 'data-testid="speaker-turn-transcript"')
    expect(text(decisions)).toContain('Showing the 2 that mention “zoning” or “land use”.')
    expect(decisions).toContain('/decisions/d1')
    expect(decisions).toContain('/decisions/d3')
    expect(decisions).not.toContain('/decisions/d2')
    expect(decisions).toMatch(/<mark[^>]*>Rezoning<\/mark> of a lot approved/)
    const transcript = part(html, 'data-testid="speaker-turn-transcript"', 'data-testid="machine-transcript-note"')
    expect(text(transcript)).toContain('2 of 4 turns mention “zoning” or “land use”')
    expect(transcript).toMatch(/<mark[^>]*>land use<\/mark>/)
    expect(transcript).not.toContain('I live nearby')
    expect(html).toContain('Show the whole meeting')
  })

  it('leaves the shares and the meeting’s own result as they were', () => {
    const shares = (html: string) => part(html, 'data-testid="speaker-shares"', 'Decisions at this meeting')
    expect(shares(render('?topic=Budget'))).toBe(shares(render()))
    expect(text(render('?topic=Zoning+And+Land+Use'))).toContain('3 decisions: 2 approved, 1 denied')
  })

  it('counts the same caption lines at the top as in the list, a phrase cut over two lines included', () => {
    const html = text(render('?topic=Zoning+And+Land+Use', { transcript_kind: 'captions' }))
    expect(html).toContain('2 decisions and 2 transcript lines that mention')
    expect(html).toContain('2 of 3 lines mention “zoning” or “land use”')
  })

  it('says plainly when nothing on record ties the topic to a moment, and shows the whole meeting', () => {
    const html = render('?topic=Procedural')
    expect(pressed(html)).toEqual(['procedural'])
    expect(text(html)).toContain('No decision or transcript turn here mentions “procedural”, so we can’t show where Procedural came up. The whole meeting is shown.')
    for (const d of DECISIONS) expect(html).toContain(`/decisions/${d.event_decision_id}`)
    expect(html).toContain('4 turns')
    expect(html).not.toContain('<mark')
  })

  it('says so when the link names a topic this meeting doesn’t have', () => {
    const html = render('?topic=data-centers')
    expect(pressed(html)).toEqual([])
    expect(text(html)).toContain('“data-centers” isn’t a topic on record for this meeting, so the whole meeting is shown.')
    expect(html).not.toContain('data-testid="decisions-on-topic"')
  })
})

describe('a transcript that can’t be read just now (#5835)', () => {
  const TURNS_KEY = ['meeting-turns', 7]
  const CAPTIONS_KEY = ['meeting-transcript', 'abcdefghijk']
  const failed = (search: string, over: object = {}) =>
    text(
      render(search, over, TURNS, (qc) => {
        unread(qc, TURNS_KEY, 'failed')
        unread(qc, CAPTIONS_KEY, 'failed')
      }),
    )

  it('says it isn’t available right now, beside the decisions that match', () => {
    for (const kind of ['speaker_turns', 'captions'])
      expect(failed('?topic=Zoning+And+Land+Use', { transcript_kind: kind })).toContain('2 decisions that mention “zoning” or “land use”. The transcript isn’t available right now.')
  })

  it('never says we have none', () => {
    expect(failed('?topic=Procedural')).toContain('No decision here mentions “procedural”. The transcript isn’t available right now, so the whole meeting is shown.')
    const none = failed('?topic=Procedural', { decisions: [] })
    expect(none).toContain('The transcript isn’t available right now, so the whole meeting is shown.')
    expect(none).not.toContain('We have no decisions or transcript')
  })

  it('says nothing of it when the captions stand in for the turns, or when we do have none', () => {
    const captions = text(render('?topic=Zoning+And+Land+Use', {}, TURNS, (qc) => unread(qc, TURNS_KEY, 'failed')))
    expect(captions).toContain('2 decisions and 2 transcript lines that mention')
    expect(captions).not.toContain('available right now')
    const none = text(render('?topic=Procedural', { decisions: [] }, [], (qc) => qc.setQueryData(CAPTIONS_KEY, { segments: [] })))
    expect(none).toContain('We have no decisions or transcript of this meeting to filter')
  })
})

describe('the Open Publica meeting page gets the same (#5835)', () => {
  const op = (search = '', before: (qc: QueryClient) => void = () => {}) => {
    const qc = client()
    qc.setQueryData(['meeting-by-video', 'openpublica:abc123'], null)
    qc.setQueryData(['openpublica-meeting', 'abc123'], {
      meeting_id: 'abc123', title: 'Testville City Council', meeting_date: '2026-12-07', body_name: 'City Council',
      jurisdiction_id: 'testville_01', jurisdiction_name: 'Testville', state_code: 'AL', topics: TOPICS, summary: null,
      video_id: null, video_url: null, source_url: null, openpublica_url: 'https://example.org/abc123',
      our_event_meeting_id: null, transcript_available: true, attribution: 'Test attribution.',
    })
    qc.setQueryData(['openpublica-transcript', 'abc123'], {
      segments: [
        { start: 1, end: 2, speaker: 'Speaker 1', text: 'The zoning case is next.' },
        { start: 2, end: 3, speaker: 'Speaker 2', text: 'Good evening.' },
      ],
    })
    before(qc)
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[`/meetings/openpublica/abc123${search}`]}>
          <Routes>
            <Route path="/meetings/openpublica/:meetingId" element={<OpenPublicaMeeting />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
  }

  it('topics as buttons near the top, and no speaker shares: its voices have no names or roles', () => {
    const html = op()
    expect(html).toContain('data-testid="topic-shares"')
    expect(html.indexOf('data-testid="topic-shares"')).toBeLessThan(html.indexOf('>Summary<'))
    expect(html).not.toContain('data-testid="speaker-shares"')
    // Their transcript is read only when a reader asks for it.
    expect(html).toContain('Show transcript')
    expect(html).toContain(NEUTRAL_LINE)
  })

  it('opens the transcript on the topic that was pressed', () => {
    const html = op('?topic=Zoning+And+Land+Use')
    expect(text(html)).toContain('Showing Zoning and Land Use : 1 transcript line that mentions “zoning” or “land use”.')
    expect(html).toContain('id="openpublica-transcript"')
    expect(text(html)).toContain('1 of 2 lines mention “zoning” or “land use”')
    expect(html).toMatch(/<mark[^>]*>zoning<\/mark>/)
    expect(html).not.toContain('Good evening.')
  })

  it('says the transcript isn’t available right now when it can’t be read', () => {
    const said = text(op('?topic=Budget', (qc) => unread(qc, ['openpublica-transcript', 'abc123'], 'failed')))
    expect(said).toContain('The transcript isn’t available right now, so the whole meeting is shown.')
    expect(said).not.toContain('We have no decisions or transcript')
  })
})
