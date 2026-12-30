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
    expect(html).toContain(`src="${SAMPLE_MP4}#t=120,180"`)
    expect(html).toContain('href="/meetings/openpublica/op123"')
    expect(html).not.toContain('i.ytimg.com')
  })

  it('does not request YouTube thumbnails for file clips in ReelStill, MomentRow, or ReelsStripView', () => {
    const reel = reelFromClip(fileClip)!
    const stillHtml = wrap(<ReelStill videoId={reel.videoId} player="file" />)
    expect(stillHtml).not.toContain('i.ytimg.com')
    expect(stillHtml).not.toContain('<img')

    const rowHtml = wrap(
      <ul>
        <MomentRow clip={fileClip} currentId="x" onPlay={() => {}} still />
      </ul>,
    )
    expect(rowHtml).not.toContain('i.ytimg.com')
    expect(rowHtml).not.toContain('<img')

    const stripHtml = wrap(<ReelsStripView reels={[reel]} total={1} />)
    expect(stripHtml).not.toContain('i.ytimg.com')
    expect(stripHtml).not.toContain('<img')
  })
})
