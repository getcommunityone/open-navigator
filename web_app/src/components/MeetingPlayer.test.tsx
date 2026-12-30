import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import MeetingPlayer, { linkTab } from './MeetingPlayer'
import type { SpeakerTurn } from './SpeakerTurnTranscript'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('react-player/youtube', () => ({ default: () => <div data-testid="video" /> }))

const TURNS: SpeakerTurn[] = [
  {
    turn_id: 'T1',
    start_seconds: 34,
    speaker_label: 's1:S1',
    speaker_role: 'official',
    speaker_display: 'Sam Smith',
    text: 'Good morning.',
  },
]
const CAPTIONS = {
  video_id: 'abcdefghijk',
  has_transcript: true,
  segment_count: 2,
  segments: [
    { start: 1, text: 'w' },
    { start: 2, text: 'woo' },
  ],
}

function render(props: { transcriptKind?: 'speaker_turns' | 'captions'; meetingId?: number }, turns?: SpeakerTurn[]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (turns) qc.setQueryData(['meeting-turns', props.meetingId], turns)
  qc.setQueryData(['meeting-transcript', 'abcdefghijk'], CAPTIONS)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MeetingPlayer videoId="abcdefghijk" summary={<div data-testid="summary" />} {...props} />
    </QueryClientProvider>,
  )
}

describe('MeetingPlayer transcript: speaker turns or captions (#3090 part 2)', () => {
  it('shows the speaker-turn transcript, under the summary, when the meeting was read', () => {
    const html = render({ transcriptKind: 'speaker_turns', meetingId: 4014 }, TURNS)
    expect(html).toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('Official · Sam Smith')
    expect(html).not.toContain('lines · press one')
    expect(html.indexOf('data-testid="summary"')).toBeLessThan(html.indexOf('data-testid="speaker-turn-transcript"'))
    expect(html).toContain('Machine transcript')
    expect(html).toContain('mishear names')
  })

  it('falls back to the caption cues when no turn came back', () => {
    const html = render({ transcriptKind: 'speaker_turns', meetingId: 4014 }, [])
    expect(html).not.toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('2 lines · press one to play it')
    expect(html).toContain('Machine transcript')
    expect(html).toContain('mishear names')
  })

  it('shows the caption cues when the meeting has no speaker turns', () => {
    const html = render({ transcriptKind: 'captions', meetingId: 4014 }, TURNS)
    expect(html).not.toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('2 lines · press one to play it')
    expect(html).toContain('Machine transcript')
    expect(html).toContain('mishear names')
  })

  it('shows no machine-transcript note while the transcript is still loading', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MeetingPlayer videoId="abcdefghijk" transcriptKind="captions" />
      </QueryClientProvider>,
    )
    expect(html).toContain('Loading transcript')
    expect(html).not.toContain('Machine transcript')
  })
})

describe('MeetingPlayer keeps the video in view beside Summary and Transcript tabs (#5678)', () => {
  const page = (props: Partial<Parameters<typeof MeetingPlayer>[0]> = {}, captions: object = CAPTIONS) => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    qc.setQueryData(['meeting-transcript', 'abcdefghijk'], captions)
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MeetingPlayer videoId="abcdefghijk" {...props} />
      </QueryClientProvider>,
    )
  }
  const summary = <div data-testid="summary">What was decided</div>
  const openTab = (html: string) => /<button[^>]*aria-selected="true"[^>]*>([^<]*)</.exec(html)?.[1]

  it('opens on the summary, with the words of the video one tap away and both on the page', () => {
    const html = page({ summary })
    expect(html).toContain('role="tablist"')
    expect(openTab(html)).toBe('Summary')
    expect(html).toContain('What was decided')
    expect(html).toContain('data-testid="cue-list"')
  })

  it('opens on the transcript from a link to it or to a moment', () => {
    expect(openTab(page({ summary, link: { hash: '#transcript', key: 'a' } }))).toBe('Transcript')
    expect(openTab(page({ summary, startAt: 90 }))).toBe('Transcript')
    expect(openTab(page({ summary, startAt: 90, link: { hash: '#summary', key: 'a' } }))).toBe('Summary')
    expect(openTab(page({ summary, link: { hash: '#money', key: 'a' } }))).toBe('Summary')
  })

  it('shows the transcript with no tabs when the page gives no summary', () => {
    const html = page()
    expect(html).not.toContain('role="tablist"')
    expect(html).toContain('2 lines · press one to play it')
    expect(html).toContain('Report a mistake')
  })

  it('lands a #transcript link on the video, not below it', () => {
    const html = page({ summary })
    expect(html.indexOf('id="transcript"')).toBeGreaterThan(-1)
    expect(html.indexOf('id="transcript"')).toBeLessThan(html.indexOf('data-testid="video"'))
  })

  it('puts what the page adds under the video, before the words on a computer and after them on a phone', () => {
    const html = page({ summary, underVideo: <p>Agenda and minutes</p> })
    const at = html.indexOf('Agenda and minutes')
    expect(at).toBeGreaterThan(html.indexOf('data-testid="video"'))
    expect(at).toBeLessThan(html.indexOf('role="tablist"'))
    expect(/<div class="([^"]*)"><p>Agenda and minutes/.exec(html)?.[1]).toContain('max-lg:order-last')
    expect(page()).not.toContain('max-lg:order-last')
  })

  it('puts it beside the video when we hold no words to show there', () => {
    const none = { ...CAPTIONS, has_transcript: false, segment_count: 0, segments: [] }
    const html = page({ underVideo: <p>Agenda and minutes</p> }, none)
    expect(html.match(/Agenda and minutes/g)).toHaveLength(1)
    expect(html).not.toContain('max-lg:order-last')
  })

  it('scrolls a long summary in its own named panel on a computer, and shows it whole on a phone', () => {
    const panel = /<div role="region" aria-label="Summary of the meeting" tabindex="0" class="([^"]*)"/.exec(page({ summary }))?.[1] ?? ''
    expect(panel).toContain('lg:overflow-y-auto')
    expect(panel.split(' ').filter((c) => c.includes('max-h') && !c.startsWith('lg:'))).toEqual([])
  })

  it('reads only its own two links', () => {
    expect([linkTab('#summary'), linkTab('#transcript'), linkTab('#money'), linkTab(''), linkTab(null)]).toEqual([
      'summary',
      'transcript',
      null,
      null,
      null,
    ])
  })
})
