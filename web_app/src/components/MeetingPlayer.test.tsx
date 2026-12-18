import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import MeetingPlayer from './MeetingPlayer'
import type { SpeakerTurn } from './SpeakerTurnTranscript'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('react-player/youtube', () => ({ default: () => <div data-testid="video" /> }))

const TURNS: SpeakerTurn[] = [
  { turn_id: 'T1', start_seconds: 34, speaker_label: 's1:S1', speaker_role: 'official', speaker_display: 'Sam Smith', text: 'Good morning.' },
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
      <MeetingPlayer videoId="abcdefghijk" belowVideo={<div data-testid="summary" />} {...props} />
    </QueryClientProvider>,
  )
}

describe('MeetingPlayer transcript: speaker turns or captions (#3090 part 2)', () => {
  it('shows the speaker-turn transcript, under the summary, when the meeting was read', () => {
    const html = render({ transcriptKind: 'speaker_turns', meetingId: 4014 }, TURNS)
    expect(html).toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('Official · Sam Smith')
    expect(html).not.toContain('cues · click to jump')
    expect(html.indexOf('data-testid="summary"')).toBeLessThan(html.indexOf('data-testid="speaker-turn-transcript"'))
    expect(html).toContain('Machine transcript')
    expect(html).toContain('mishear names')
  })

  it('falls back to the caption cues when no turn came back', () => {
    const html = render({ transcriptKind: 'speaker_turns', meetingId: 4014 }, [])
    expect(html).not.toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('2 cues · click to jump')
    expect(html).toContain('Machine transcript')
    expect(html).toContain('mishear names')
  })

  it('shows the caption cues when the meeting has no speaker turns', () => {
    const html = render({ transcriptKind: 'captions', meetingId: 4014 }, TURNS)
    expect(html).not.toContain('data-testid="speaker-turn-transcript"')
    expect(html).toContain('2 cues · click to jump')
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
