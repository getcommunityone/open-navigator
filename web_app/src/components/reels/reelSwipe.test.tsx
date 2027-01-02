// @vitest-environment node
// Paging through Reels by swipe, wheel and the buttons beside the card (#5643), and what the Topic map is narrowed to.
// Every clip and count here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { ReelsOverview } from '../../api/reelMap'
import api from '../../lib/api'
import { reelFromClip } from '../../utils/reels'
import { sinceFor, themesTitle, WHENS, whenSaid } from '../../utils/reelMap'
import AllFilter from './map/AllFilter'
import AllTowns from './map/AllTowns'
import ReelPager from './ReelPager'
import ReelStage from './ReelStage'
import { ReelPeek, SwipeStamp } from './ReelSwipe'
import { cardStyle, LEAVE_MS, newWheel, SWIPE_DISTANCE, useCardSwipe, wheelIsForClips, wheelStep, type CardDrag } from './useCardSwipe'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

const clip = (id: string, headline: string) =>
  reelFromClip({
    reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 1, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 5,
    end_seconds: 65, headline, jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville city', state_code: 'AL',
    state: 'Alabama', body_name: 'City Council', meeting_date: '2026-09-02', topics: [], topic_mentions: null, matched_phrases: [],
  } as Parameters<typeof reelFromClip>[0])!
const drag = (over: Partial<CardDrag>): CardDrag => ({ axis: 'y', dx: 0, dy: 0, leaving: null, ...over })
const wrap = (node: React.ReactNode, qc = new QueryClient()) =>
  renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
const none = () => {}

describe('the buttons beside the card', () => {
  it('are the card’s clip buttons and the pager’s meeting buttons (#5900)', () => {
    const stage = wrap(<ReelStage reel={clip('a', 'A test item')} playing={false} following={false} onPlay={none} onAction={none} onMap={none} />)
    expect(stage.match(/aria-label="(Prev: the clip before|Next clip)"/g)).toHaveLength(2)
    const pager = wrap(<ReelPager canPrevious canNext onPrevious={none} onNext={none} />)
    expect(pager.match(/aria-label="(Meeting before|Next meeting)"/g)).toHaveLength(2)
    expect(pager).not.toMatch(/aria-label="(Prev: the clip before|Next clip)"/)
  })

  it('skip 15 seconds under a playing clip, and go back to the one before by its name (#5900)', () => {
    const card = (over: { playing: boolean; backTo?: string }) =>
      wrap(<ReelStage reel={clip('a', 'A test item')} following={false} onPlay={none} onAction={none} onMap={none} onBack={none} {...over} />)
    const both = card({ playing: true, backTo: 'The one before' })
    for (const said of ['aria-label="Back 15 seconds"', 'aria-label="Forward 15 seconds"', 'data-testid="reel-back"', 'Back to: The one before']) expect(both).toContain(said)
    expect(card({ playing: true })).not.toContain('reel-back')
    expect(card({ playing: false, backTo: 'The one before' })).not.toContain('15 seconds')
    expect(card({ playing: false })).not.toContain('reel-under')
  })

  it('are off at the ends of the list', () => {
    const buttons = wrap(<ReelPager canPrevious={false} canNext onPrevious={none} onNext={none} />).split('<button').slice(1)
    expect(buttons.map((b) => b.includes(' aria-disabled="true"'))).toEqual([true, false])
    // Only marked off: a button that goes dead under the keyboard loses the reader's place.
    expect(buttons.join('')).not.toContain(' disabled=""')
  })
})

describe('dragging a card', () => {
  const [before, after] = [clip('b', 'The one before'), clip('c', 'The one after')]

  it('shows the meeting coming up or down, the clip coming sideways, and nothing past the end', () => {
    const [up, down] = [clip('d', 'From the next meeting'), clip('e', 'From the meeting before')]
    const peek = (over: Partial<CardDrag>) => wrap(<ReelPeek drag={drag(over)} previous={before} next={after} previousMeeting={down} nextMeeting={up} />)
    expect(peek({ dy: -40 })).toContain('From the next meeting')
    expect(peek({ dy: 40 })).toContain('From the meeting before')
    expect(peek({ axis: 'x', dx: -40 })).toContain('The one after')
    expect(peek({ axis: 'x', dx: 40 })).toContain('The one before')
    expect(wrap(<ReelPeek drag={drag({ dy: 40 })} nextMeeting={up} />)).toBe('')
    expect(wrap(<ReelPeek drag={null} previous={before} next={after} />)).toBe('')
  })

  it('says where lifting the finger will go', () => {
    const stamp = (over: Partial<CardDrag>, same = true) => wrap(<SwipeStamp drag={drag(over)} sameMeeting={{ next: same, previous: same }} />)
    expect(stamp({ axis: 'x', dx: -SWIPE_DISTANCE })).toContain('Next in this meeting')
    expect(stamp({ axis: 'x', dx: -SWIPE_DISTANCE }, false)).toContain('Next clip')
    expect(stamp({ axis: 'x', dx: SWIPE_DISTANCE })).toContain('Earlier in this meeting')
    expect(stamp({ axis: 'x', dx: SWIPE_DISTANCE }, false)).toContain('Clip before')
    expect(stamp({ dy: -SWIPE_DISTANCE })).toContain('Next meeting')
    expect(stamp({ dy: SWIPE_DISTANCE })).toContain('Meeting before')
  })

  it('moves with the finger and leaves the way it was thrown', () => {
    expect(cardStyle(null)).not.toHaveProperty('transform')
    expect(cardStyle(drag({ dy: -30 }))).toMatchObject({ transform: 'translateY(-30px)', transition: 'none' })
    expect(cardStyle(drag({ dy: -90, leaving: 'nextMeeting' }))).toMatchObject({ transform: 'translateY(-100%)' })
    expect(cardStyle(drag({ axis: 'x', dx: -100, leaving: 'next' }))).toMatchObject({ transform: 'translateX(-100%)' })
    expect(cardStyle(drag({ axis: 'x', dx: 100, leaving: 'previous' }))).toMatchObject({ transform: 'translateX(100%)' })
    // Just swiped: a card that stays, with its player, is put back at once.
    expect(cardStyle(null, true)).toMatchObject({ transition: 'none' })
  })

  it('does not animate for a reader who asks for less motion', () => {
    const css = readFileSync(new URL('./reelSwipe.css', import.meta.url), 'utf8')
    expect(css.split('prefers-reduced-motion: reduce')[1]).toContain('animation: none')
  })
})

describe('letting a card go', () => {
  const steps = { canPrevious: true, canNext: true, onAction: vi.fn(), onTap: vi.fn() }
  beforeEach(() => {
    vi.useFakeTimers()
    vi.stubGlobal('window', { setTimeout, clearTimeout })
    steps.onAction.mockClear()
    steps.onTap.mockClear()
  })
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  /** Press, move to each point, and lift at the last one, `ms` later. */
  const swipe = (points: [number, number][], { ms = 1000, on = '', ...over }: { ms?: number; on?: string; canNext?: boolean; canNextMeeting?: boolean } = {}) => {
    let card!: ReturnType<typeof useCardSwipe>['handlers']
    const Card = () => {
      card = useCardSwipe({ ...steps, ...over }).handlers
      return null
    }
    renderToStaticMarkup(<Card />)
    const event = ([x, y]: [number, number], timeStamp: number) =>
      ({ pointerId: 1, isPrimary: true, button: 0, buttons: 1, pointerType: 'touch', clientX: x, clientY: y, timeStamp, currentTarget: {},
        target: { closest: (s: string) => (on && s.includes(on) ? {} : null) } }) as unknown as React.PointerEvent
    card.onPointerDown(event([0, 0], 0))
    points.forEach((p) => card.onPointerMove(event(p, ms)))
    card.onPointerUp(event(points[points.length - 1] ?? [0, 0], ms))
    vi.advanceTimersByTime(LEAVE_MS)
    const click = { detail: 1, preventDefault: vi.fn(), stopPropagation: vi.fn() }
    card.onClickCapture(click as unknown as React.MouseEvent)
    return { did: steps.onAction.mock.calls.map(([a]) => a), clickStopped: click.stopPropagation.mock.calls.length > 0 }
  }

  it('goes through a meeting’s clips sideways, and from meeting to meeting up and down', () => {
    for (const [to, did] of [[[-SWIPE_DISTANCE, 0], 'next'], [[SWIPE_DISTANCE, 0], 'previous'], [[0, -SWIPE_DISTANCE], 'nextMeeting'], [[0, SWIPE_DISTANCE], 'previousMeeting']] as const) {
      steps.onAction.mockClear()
      expect(swipe([[to[0] / 4, to[1] / 4], [to[0], to[1]]]).did).toEqual([did])
    }
  })

  it('does nothing for a slow drag let go early, or past the last one', () => {
    expect(swipe([[0, -20], [0, 1 - SWIPE_DISTANCE]]).did).toEqual([])
    expect(swipe([[-20, 0], [1 - SWIPE_DISTANCE, 0]]).did).toEqual([])
    expect(swipe([[-20, 0], [-200, 0]], { canNext: false }).did).toEqual([])
    expect(swipe([[0, -20], [0, -200]], { canNextMeeting: false }).did).toEqual([])
    expect(steps.onTap).not.toHaveBeenCalled()
  })

  it('takes a quick flick either way', () => {
    expect(swipe([[0, -20], [0, -40]], { ms: 60 }).did).toEqual(['nextMeeting'])
    steps.onAction.mockClear()
    expect(swipe([[-20, 0], [-40, 0]], { ms: 60 }).did).toEqual(['next'])
  })

  it('plays on a press of the picture, and a drag begun on a link never opens it', () => {
    expect(swipe([])).toEqual({ did: [], clickStopped: false })
    expect(steps.onTap).toHaveBeenCalledTimes(1)
    expect(swipe([], { on: 'a,button' }).clickStopped).toBe(false)
    expect(steps.onTap).toHaveBeenCalledTimes(1)
    expect(swipe([[0, -30]], { on: 'a,button' }).clickStopped).toBe(true)
  })
})

describe('the wheel over the card', () => {
  const page = (scrollHeight: number) => vi.stubGlobal('document', { documentElement: { scrollHeight, clientHeight: 600 } })
  const slot = (columnHeight = 600) => ({ closest: () => ({ scrollHeight: columnHeight, clientHeight: 600 }) }) as unknown as HTMLElement
  const over = (inside: boolean) => ({ closest: () => (inside ? {} : null) }) as unknown as Element
  const turn = { ctrlKey: false, deltaX: 0, deltaY: 60 }
  afterEach(() => vi.unstubAllGlobals())

  it('changes one clip for one gesture, however long it runs, and one more after a rest', () => {
    const wheel = newWheel()
    const at = (timeStamp: number, deltaY: number, deltaMode = 0) => wheelStep(wheel, { timeStamp, deltaY, deltaMode })
    expect([at(0, 15), at(16, 15), at(32, 15), at(48, 120), at(200, 120)]).toEqual([null, null, 'next', null, null])
    expect(at(401, -40)).toBe('previous')
    expect(at(700, 1, 1)).toBe('next')
    expect(at(1000, 39)).toBeNull()
  })

  it('leaves the page to scroll when the window or the column is too short', () => {
    page(600)
    expect(wheelIsForClips({ ...turn, target: over(true) }, slot())).toBe(true)
    expect(wheelIsForClips({ ...turn, target: over(true) }, slot(900))).toBe(false)
    page(900)
    expect(wheelIsForClips({ ...turn, target: over(true) }, slot())).toBe(false)
  })

  it('leaves Details, a pinch and a sideways turn alone', () => {
    page(600)
    expect(wheelIsForClips({ ...turn, target: over(false) }, slot())).toBe(false)
    expect(wheelIsForClips({ ...turn, target: over(true), ctrlKey: true }, slot())).toBe(false)
    expect(wheelIsForClips({ ...turn, target: over(true), deltaX: 90 }, slot())).toBe(false)
  })
})

describe('the Topic map narrowed by topic and date', () => {
  const overview: ReelsOverview = {
    kinds: ['decision', 'topic'], total: 2, places: [], meetings: 9, first_date: '2025-01-27', latest_date: '2026-01-02', themes: [{ theme: 'Parks', moments: 2 }], topics: [],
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

  it('opens a town with no meeting page at its newest recording, where Reels can’t play just what is listed', () => {
    const towns = [{ ...overview.towns[0], latest_meeting_id: null }]
    const html = (when: 'any' | 'month', video: string | null = 'abcdefghijk') => {
      const qc = new QueryClient()
      const data = { ...overview, towns: towns.map((t) => ({ ...t, latest_video_id: video })) }
      for (const theme of [null, 'Parks']) qc.setQueryData(['reels', 'overview', theme, sinceFor(when) ?? null], data)
      qc.setQueryData(['reels', 'overview'], data)
      return wrap(<AllTowns tab="map" theme={null} when={when} onTown={none} onChoose={none} onPlay={none} currentId={null as never} />, qc)
    }
    expect(html('month')).toMatch(/<a [^>]*data-testid="map-town"[^>]*href="\/meetings\/video\/abcdefghijk"|<a [^>]*href="\/meetings\/video\/abcdefghijk"[^>]*data-testid="map-town"/)
    expect(html('any')).toMatch(/<button [^>]*data-testid="map-town"/)
    // Nothing to open: a row that doesn't look like it can be pressed.
    expect(html('month', null)).toMatch(/<div [^>]*data-testid="map-town"/)
  })

  it('asks the API for the same kinds the list plays, with the topic and date', async () => {
    const { fetchReelsOverview } = await import('../../api/reelMap')
    await fetchReelsOverview({ theme: 'Parks', since: '2026-12-01' })
    expect(vi.mocked(api.get)).toHaveBeenLastCalledWith('/reels/overview', { params: { kinds: 'decision,topic,viral,side', theme: 'Parks', since: '2026-12-01' } })
  })
})
