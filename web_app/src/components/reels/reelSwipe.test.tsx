// @vitest-environment node
// Paging through Reels by swipe, wheel and the buttons beside the card (#5643), and what the Topic map is narrowed to.
// Every clip and count here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import type { ReelsOverview } from '../../api/reelMap'
import api from '../../lib/api'
import { reelFromClip } from '../../utils/reels'
import { sinceFor, themesTitle, WHENS, whenSaid } from '../../utils/reelMap'
import AllFilter from './map/AllFilter'
import AllTowns from './map/AllTowns'
import ReelPager from './ReelPager'
import ReelStage from './ReelStage'
import { ReelPeek, SwipeStamp } from './ReelSwipe'
import { cardStyle, SIDE_DISTANCE, type CardDrag } from './useCardSwipe'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

const clip = (id: string, headline: string) =>
  reelFromClip({
    reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 1, video_id: 'abcdefghijk', start_seconds: 5,
    end_seconds: 65, headline, jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville city', state_code: 'AL',
    state: 'Alabama', body_name: 'City Council', meeting_date: '2026-09-02', topics: [], topic_mentions: null, matched_phrases: [],
  } as Parameters<typeof reelFromClip>[0])!
const drag = (over: Partial<CardDrag>): CardDrag => ({ axis: 'y', dx: 0, dy: 0, leaving: null, ...over })
const wrap = (node: React.ReactNode, qc = new QueryClient()) =>
  renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
const none = () => {}

describe('the buttons beside the card', () => {
  const stage = (arrows: boolean) =>
    wrap(<ReelStage reel={clip('a', 'A test item')} playing={false} following={false} arrows={arrows} onPlay={none} onAction={none} onMap={none} />)

  it('are the only Prev and Next on the page', () => {
    expect(stage(false).match(/aria-label="(Prev: the clip before|Next clip)"/g)).toHaveLength(2)
    expect(stage(true)).not.toMatch(/aria-label="(Prev: the clip before|Next clip)"/)
    const pager = wrap(<ReelPager canPrevious canNext onPrevious={none} onNext={none} />)
    expect(pager.match(/aria-label="(Prev: the clip before|Next clip)"/g)).toHaveLength(2)
  })

  it('are off at the ends of the list', () => {
    const buttons = wrap(<ReelPager canPrevious={false} canNext onPrevious={none} onNext={none} />).split('<button').slice(1)
    expect(buttons.map((b) => b.includes(' disabled=""'))).toEqual([true, false])
  })
})

describe('dragging a card', () => {
  const [before, after] = [clip('b', 'The one before'), clip('c', 'The one after')]

  it('shows the next clip going up and the last one coming down, and nothing past the end', () => {
    expect(wrap(<ReelPeek drag={drag({ dy: -40 })} previous={before} next={after} />)).toContain('The one after')
    expect(wrap(<ReelPeek drag={drag({ dy: 40 })} previous={before} next={after} />)).toContain('The one before')
    expect(wrap(<ReelPeek drag={drag({ dy: 40 })} next={after} />)).toBe('')
    expect(wrap(<ReelPeek drag={null} previous={before} next={after} />)).toBe('')
  })

  it('says what lifting the finger will do, and that following turns on the weekly email', () => {
    const stamp = (dx: number, following = false, town: string | null = 'Testville') =>
      wrap(<SwipeStamp drag={drag({ axis: 'x', dx })} town={town} following={following} />)
    expect(stamp(SIDE_DISTANCE)).toContain('Follow Testville')
    expect(stamp(SIDE_DISTANCE)).toContain('Turns on its weekly email')
    expect(stamp(SIDE_DISTANCE, true)).toContain('Next clip')
    expect(stamp(SIDE_DISTANCE, false, null)).toContain('Next clip')
    expect(stamp(-SIDE_DISTANCE)).toContain('Skip')
  })

  it('moves with the finger and leaves the way it was thrown', () => {
    expect(cardStyle(null)).not.toHaveProperty('transform')
    expect(cardStyle(drag({ dy: -30 }))).toMatchObject({ transform: 'translateY(-30px)', transition: 'none' })
    expect(cardStyle(drag({ dy: -90, leaving: 'next' }))).toMatchObject({ transform: 'translateY(-100%)' })
    expect(cardStyle(drag({ axis: 'x', dx: 100, leaving: 'follow' }))).toMatchObject({ transform: 'translateX(120%) rotate(12deg)' })
  })

  it('does not animate for a reader who asks for less motion', () => {
    const css = readFileSync(new URL('./reelSwipe.css', import.meta.url), 'utf8')
    expect(css.split('prefers-reduced-motion: reduce')[1]).toContain('animation: none')
  })
})

describe('the Topic map narrowed by topic and date', () => {
  const overview: ReelsOverview = {
    kinds: ['decision', 'topic'], total: 2, themes: [{ theme: 'Parks', moments: 2 }], topics: [],
    towns: [{ jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville city', latest_date: '2026-12-20', latest_meeting_id: 1, latest_video_id: 'abcdefghijk', meetings: 1, moments: 2, state: 'Alabama', state_code: 'AL' }],
  } as unknown as ReelsOverview

  it('counts back in whole days on the reader’s calendar', () => {
    const today = new Date(2026, 11, 30, 23, 30)
    expect(WHENS.map((w) => sinceFor(w.value, today))).toEqual([undefined, '2026-11-30', '2026-09-30', '2025-12-30'])
    expect(whenSaid('any')).toBe('')
    expect(themesTitle([{ label: 'A', count: 2 }, { label: 'B', count: 2 }], 9, 14)).toContain('14 topics')
  })

  it('keeps a chosen topic in the menu when these dates have none of it', () => {
    const qc = new QueryClient()
    qc.setQueryData(['reels', 'overview'], { ...overview, themes: [] })
    const html = wrap(<AllFilter theme="Parks" onTheme={none} when="any" onWhen={none} />, qc)
    expect(html).toMatch(/<option value="Parks" selected="">[^<]*\(0\)/)
  })

  it('offers "Play all" only where Reels would play exactly what is listed: never for a date', () => {
    const at = (when: 'any' | 'month', theme: string | null) => {
      const qc = new QueryClient()
      const since = sinceFor(when)
      qc.setQueryData(['reels', 'overview'], overview)
      qc.setQueryData(['reels', 'overview', null, since ?? null], overview)
      qc.setQueryData(['reels', 'overview', theme, since ?? null], overview)
      return wrap(<AllTowns tab="timeline" theme={theme} when={when} onTown={none} onChoose={none} onPlay={none} currentId={null as never} />, qc)
    }
    expect(at('any', 'Parks')).toContain('Play all')
    expect(at('month', 'Parks')).not.toContain('Play all')
    expect(at('month', 'Parks')).toContain('past 30 days')
  })

  it('asks the API for the same kinds the list plays, with the topic and date', async () => {
    const { fetchReelsOverview } = await import('../../api/reelMap')
    await fetchReelsOverview({ theme: 'Parks', since: '2026-12-01' })
    expect(vi.mocked(api.get)).toHaveBeenLastCalledWith('/reels/overview', { params: { kinds: 'decision,topic', theme: 'Parks', since: '2026-12-01' } })
  })
})
