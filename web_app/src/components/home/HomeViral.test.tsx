import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { Reel } from '../../utils/reels'
import { HomeViralView, pictures, VIRAL_MIN_VIEWS, viralBasis, viralMoments } from './HomeViral'

const clip = (id: string, views: number | null, over: Partial<Reel> = {}): Reel => ({
  id,
  kind: 'viral',
  meetingId: null,
  videoId: `v-${id}`,
  player: 'youtube',
  mediaUrl: null,
  start: 10,
  end: 60,
  headline: `Headline ${id}`,
  outcome: null,
  voteYes: null,
  voteNo: null,
  theme: null,
  summary: null,
  jurisdictionId: null,
  stateCode: 'GA',
  townName: 'Testville',
  place: 'Testville, GA',
  bodyName: null,
  date: '2026-04-10',
  topics: [],
  topicMentions: null,
  matchedPhrases: [],
  viralViewCount: views,
  viralCheckedDate: '2027-01-01',
  meetingUrl: '/meetings/video/x',
  decisionUrl: null,
  ...over,
})

const draw = (reels: Reel[], pending = false) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeViralView reels={reels} pending={pending} />
    </MemoryRouter>,
  )

describe('Top-10 viral moments row on Home (#6058)', () => {
  it('lists the most viewed first, and none below the verified view threshold', () => {
    const got = viralMoments([
      clip('few', VIRAL_MIN_VIEWS - 1),
      clip('b', 467_719),
      clip('unknown', null),
      clip('a', 4_429_483),
      clip('topic', 900_000, { kind: 'topic' }),
    ])
    expect(got.map((r) => r.id)).toEqual(['a', 'b'])
  })

  it('keeps one clip per meeting', () => {
    expect(viralMoments([clip('a', 300_000, { videoId: 'same' }), clip('b', 300_000, { videoId: 'same' })])).toHaveLength(1)
  })

  it('renders outlined side rank numbers, overlaid title, bottom view tag, and place/date', () => {
    const html = draw([clip('chicago', 4_429_483), clip('ravenna', 1_300_000)])
    expect(html).toContain('href="/reels?kinds=viral&amp;reel=chicago"')
    expect([...html.matchAll(/data-testid="home-viral-rank"><span class="sr-only">Number (\d+)<\/span>/g)].map((m) => m[1])).toEqual(['1', '2'])
    expect(html).toContain('stroke="#a8a29e"')
    expect(html).toContain('data-testid="home-viral-tag"')
    expect(html).toContain('4.4M+ views')
    expect(html).toContain('1.3M+ views')
    expect(html).toContain('Headline chicago')
    expect(html).toContain('Testville, GA')
    expect(html).toContain('2026')
    expect(html).toContain('<ol ')
  })

  it('uses hand-picked better frames, archive.org thumbnails, and portal reel stills for file clips', () => {
    const file = { player: 'file' as const, mediaUrl: 'https://archive.org/download/worma-City_Council/City_Council.mp4' }
    const portal = { player: 'file' as const, mediaUrl: 'https://cpmedia.azureedge.net/pittsburgca/d90beb74f5.mp4' }
    expect(pictures(clip('a', 402_000, { videoId: 'PggYDUr7rPI' }))[0]?.src).toBe('https://i.ytimg.com/vi/PggYDUr7rPI/hq1.jpg')
    expect(draw([clip('a', 402_000, { ...file, videoId: 'PggYDUr7rPI' })])).toContain('src="https://i.ytimg.com/vi/PggYDUr7rPI/hq1.jpg"')
    expect(draw([clip('a', 402_000, file)])).toContain('src="https://archive.org/services/img/worma-City_Council"')
    expect(pictures(clip('viral-pittsburg-2026-07-20', 1_700_000, portal))[0]?.src).toContain('/reels/stills/viral-pittsburg-2026-07-20.jpg')
  })

  it('caps at ten cards and renders nothing when empty', () => {
    expect(draw(Array.from({ length: 12 }, (_, n) => clip(String(n), 200_000))).split('data-testid="home-viral-card"')).toHaveLength(11)
    expect(draw([])).toBe('')
  })

  it('shows scroll arrows only when more than five cards exist', () => {
    const row = (n: number) => draw(Array.from({ length: n }, (_, i) => clip(String(i), 200_000)))
    expect(row(5)).not.toContain('More viral moments')
    expect(row(6)).toContain('aria-label="More viral moments"')
  })

  it('holds space while loading without showing view counts', () => {
    const html = draw([], true)
    expect(html).toContain('data-testid="home-viral"')
    expect(html).not.toContain(' views')
  })

  it('discloses view source, check date, and threshold in HowCalculated basis', () => {
    const words = viralBasis([clip('a', 300_000)])
    expect(words).toContain('January 1, 2027')
    expect(words).toContain('not views on CommunityOne')
    expect(words).toContain('100,000')
  })
})
