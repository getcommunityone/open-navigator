// Curated viral full-segment clips (#5959): neutral badge, no Summary prefix, Vimeo iframe playback, and details provenance.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import ReelDetails from './ReelDetails'
import ReelStage from './ReelStage'
import { ReelsStripView } from './ReelsStrip'
import MomentRow from './map/MomentRow'
import { reelFromClip, type Reel } from '../../utils/reels'

const noop = vi.fn()

function viralReel(over: Partial<Reel> = {}): Reel {
  return {
    id: 'viral-ravenna-2026-04-10',
    kind: 'viral',
    meetingId: null,
    videoId: 'MrVXTejK4kI',
    player: 'youtube',
    mediaUrl: null,
    start: 2186,
    end: 2448,
    headline: 'Resident speaks against proposed AI data center and water use',
    outcome: null,
    voteYes: null,
    voteNo: null,
    theme: null,
    summary: null,
    jurisdictionId: 'ravenna_3965592',
    stateCode: 'OH',
    townName: 'Ravenna',
    place: 'Ravenna, OH',
    bodyName: 'Planning Committee',
    date: '2026-04-10',
    topics: [{ slug: 'viral', name: 'Viral' }],
    topicMentions: null,
    matchedPhrases: [],
    viralCategory: 'development_projects',
    viralViewCount: 1300000,
    viralSourceUrl: 'https://www.tiktok.com/@moreperfectunion/video/7628276009485258014',
    viralCheckedDate: '2026-12-31',
    meetingUrl: '/meetings/video/MrVXTejK4kI?t=2186',
    decisionUrl: null,
    ...over,
  }
}

const wrap = (node: React.ReactNode) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)

describe('viral reels (#5959)', () => {
  it('renders amber viral badge with view count and without Summary prefix on ReelStage', () => {
    const html = wrap(<ReelStage reel={viralReel()} playing={false} following={false} onPlay={noop} onAction={noop} onMap={noop} />)
    expect(html).toContain('Viral · 1.3M+ views')
    const badge = html.match(/data-testid="reel-viral-badge">.*?<\/div>/)?.[0] ?? ''
    expect(badge).toContain('bg-amber-300')
    expect(badge).not.toContain('border-teal')
    expect(html).toContain('Development projects')
    expect(html).not.toContain('Summary:')
    expect(html).not.toContain('· Summary')
  })

  it('falls back to Viral without views when viralViewCount is null', () => {
    const html = wrap(<ReelStage reel={viralReel({ viralViewCount: null })} playing={false} following={false} onPlay={noop} onAction={noop} onMap={noop} />)
    const badge = html.match(/data-testid="reel-viral-badge">.*?<\/div>/)?.[0] ?? ''
    expect(badge).toContain('>Viral<')
    expect(badge).not.toContain('views')
  })

  it('renders Vimeo iframe when player is vimeo', () => {
    const v = viralReel({ id: 'viral-vimeo-1', videoId: 'vimeo:1251798739', player: 'vimeo', mediaUrl: 'https://vimeo.com/1251798739', start: 2852, end: 3031 })
    const html = wrap(<ReelStage reel={v} playing following={false} onPlay={noop} onAction={noop} onMap={noop} />)
    expect(html).toContain('data-testid="reel-vimeo-player"')
    expect(html).toContain('https://player.vimeo.com/video/1251798739?dnt=1#t=2852s')
  })

  it('renders reported views and source link in ReelDetails', () => {
    const html = wrap(<ReelDetails reel={viralReel()} onClose={noop} onSkip={noop} />)
    expect(html).toContain('Full segment from the official public meeting recording.')
    expect(html).toContain('1,300,000')
    expect(html).toContain('View the viral post')
    expect(html).toContain('href="https://www.tiktok.com/@moreperfectunion/video/7628276009485258014"')
  })

  it('renders Viral badge with views and Viral clips link in ReelsStripView', () => {
    const html = wrap(<ReelsStripView reels={[viralReel()]} total={1} />)
    expect(html).toContain('data-testid="strip-viral-badge"')
    expect(html).toContain('Viral · 1.3M+ views')
    expect(html).toContain('data-testid="home-reels-viral"')
    expect(html).toContain('>Viral clips<')
    expect(html).toContain('href="/reels?kinds=viral"')
  })

  it('renders amber viral badge with view count in MomentRow', () => {
    const html = wrap(
      <MomentRow
        clip={{
          reel_id: 'viral-ravenna-2026-04-10',
          kind: 'viral',
          event_decision_id: null,
          event_meeting_id: null,
          video_id: 'MrVXTejK4kI',
          player: 'youtube',
          media_url: null,
          start_seconds: 2186,
          end_seconds: 2448,
          headline: 'Resident speaks against proposed AI data center and water use',
          jurisdiction_id: 'ravenna_3965592',
          jurisdiction_name: 'Ravenna',
          state_code: 'OH',
          viral_category: 'development_projects',
          viral_view_count: 1300000,
          topics: [],
          matched_phrases: [],
        }}
        currentId=""
        onPlay={noop}
      />,
    )
    expect(html).toContain('data-testid="moment-viral-badge"')
    expect(html).toContain('Viral · 1.3M+ views')
    expect(html).toContain('bg-amber-300')
  })

  it('maps viral API clip with 15-360s duration and vimeo URL in reelFromClip', () => {
    const r = reelFromClip({
      reel_id: 'viral-vimeo-1',
      kind: 'viral',
      event_decision_id: null,
      event_meeting_id: null,
      video_id: 'platform:abc',
      player: 'vimeo',
      media_url: 'https://vimeo.com/1251798739',
      start_seconds: 2852,
      end_seconds: 3031,
      headline: 'Student addresses council on schedule and salaries',
      jurisdiction_id: 'chicago_1714000',
      state_code: 'IL',
      viral_category: 'challenging_officials',
      viral_view_count: 2600105,
      viral_source_url: 'https://youtube.com/shorts/XPPe8p3HFXA',
      viral_checked_date: '2026-12-31',
      topics: [],
      matched_phrases: [],
    })
    expect(r).not.toBeNull()
    expect(r!.player).toBe('vimeo')
    expect(r!.end - r!.start).toBe(179)
    expect(r!.decisionUrl).toBeNull()
    expect(r!.meetingUrl).toBe('/meetings/platform/abc?t=2852')
  })
})
