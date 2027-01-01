// @vitest-environment node
// Open Publica file clips on Reels (#5702): HTML5 <video>, /meetings/openpublica/:id links, and zero broken i.ytimg.com stills.
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { ReelClip } from '../../api/reels'
import { reelFromClip } from '../../utils/reels'
import MomentRow from './map/MomentRow'
import ReelStage from './ReelStage'
import { ReelsStripView } from './ReelsStrip'
import ReelStill from './ReelStill'
import { ReelPeek } from './ReelSwipe'

const SAMPLE_MP4 = 'https://archive.org/download/test-town-2026-01-02/meeting.mp4'
const fileClip: ReelClip = {
  reel_id: 'topic-op1',
  kind: 'topic',
  event_decision_id: null,
  event_meeting_id: null,
  video_id: 'openpublica:op123',
  player: 'file',
  media_url: SAMPLE_MP4,
  start_seconds: 120,
  end_seconds: 180,
  headline: 'Housing',
  jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city',
  state_code: 'AL',
  state: 'Alabama',
  body_name: 'City Council',
  meeting_date: '2025-09-02',
  topics: [{ slug: 'housing', name: 'Housing' }],
  topic_mentions: 5,
  matched_phrases: ['housing'],
}

const wrap = (node: ReactNode) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>{node}</MemoryRouter>
    </QueryClientProvider>,
  )

describe('Open Publica file clips in Reels (#5702)', () => {
  it('renders FileReelPlayer (<video>) when playing and links headline to /meetings/openpublica/:id', () => {
    const reel = reelFromClip(fileClip)!
    const html = wrap(
      <ReelStage
        reel={reel}
        playing
        following={false}
        onPlay={() => {}}
        onAction={() => {}}
        onMap={() => {}}
      />,
    )
    expect(html).toContain('<video')
    expect(html).not.toContain('<iframe')
    expect(html).toContain(`src="${SAMPLE_MP4}?start=120&amp;end=180"`)
    expect(html).toContain('href="/meetings/openpublica/op123"')
    expect(html).not.toContain('i.ytimg.com')
  })

  it('renders ClipCaptions for Open Publica file clips when timed cues are available (#5801)', () => {
    const reel = reelFromClip(fileClip)!
    const qc = new QueryClient()
    qc.setQueryData(['meeting-transcript', 'openpublica:op123'], {
      video_id: 'openpublica:op123',
      has_transcript: true,
      segment_count: 2,
      segments: [
        { start: 121, text: 'The council discussed affordable housing.' },
        { start: 125, text: 'my name is Jane Example' },
      ],
    })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <ReelStage reel={reel} playing following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('<video')
    expect(html).toContain('data-testid="reel-captions"')
  })

  it('shows the Internet Archive’s own still for a clip it hosts, never one from YouTube, in the card, a list, the strip and a swipe (#5834)', () => {
    const reel = reelFromClip(fileClip)!
    const drawn = (r: typeof reel, clip: typeof fileClip) => [
      wrap(<ReelStill id={r.id} videoId={r.videoId} player="file" mediaUrl={r.mediaUrl} />),
      wrap(<ul><MomentRow clip={clip} currentId="x" onPlay={() => {}} still /></ul>),
      wrap(<ReelsStripView reels={[r]} total={1} />),
      wrap(<ReelPeek drag={{ axis: 'y', dx: 0, dy: -40, leaving: null }} nextMeeting={r} />),
    ]
    for (const html of drawn(reel, fileClip)) {
      expect(html).toContain('src="https://archive.org/services/img/test-town-2026-01-02"')
      expect(html).not.toContain('i.ytimg.com')
    }
    // A file on a city's own portal has the frame we took from the clip (#6055).
    const media_url = 'https://video.example.org/sample.mp4'
    for (const html of drawn({ ...reel, mediaUrl: media_url }, { ...fileClip, media_url })) {
      expect(html).toContain(`src="/api/reels/stills/${encodeURIComponent(reel.id)}.jpg"`)
      expect(html).not.toMatch(/i\.ytimg\.com|archive\.org/)
    }
  })
})

describe('a YouTube recording played from archive.org (#6010)', () => {
  it('plays the copy at its own second and keeps the recording’s page', () => {
    const reel = reelFromClip({ ...fileClip, video_id: 'abcdefghijk', media_offset_seconds: 272.5, start_seconds: 1181, end_seconds: 1296 })!
    const html = wrap(<ReelStage reel={reel} playing following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} />)
    expect(html).toContain(`src="${SAMPLE_MP4}?start=1453&amp;end=1569"`)
    expect(html).not.toContain('<iframe')
    expect([reel.start, reel.end]).toEqual([1181, 1296])
    expect(reel.meetingUrl).toContain('abcdefghijk')
  })
})
