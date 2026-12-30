// Home's three picture tiles (#5532). Every place and count here is a test stand-in: none of this is served.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import { mapsEntryHref } from '../../utils/dataExplorerPaths'
import HomeTiles, { HomeTilesView, weeklySample, weeklyTile } from './HomeTiles'

// The Reels tile reads the reader's town: none here (ReelsStrip.test covers one).
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: false }) }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), savedNow: () => null, useSavedLocation: () => null }))
vi.mock('../feed/useReaderFollows', () => ({ useReaderFollows: () => ({ signedIn: false, follows: [], pending: false, failed: false }) }))

const town = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }
const sample = { jurisdiction_id: 'otherton_0100002', display_name: 'Otherton, Alabama', week_start: '2026-12-07', week_end: '2026-12-13', reason: null }
const none = { jurisdiction_id: null, display_name: null, week_start: null, week_end: null, reason: 'no editions yet' }
type View = Parameters<typeof HomeTilesView>[0]
const draw = (over: Partial<View> = {}) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeTilesView clipVideoId="abcdefghijk" clips={2325} weekly={weeklySample(sample)} photo={null} {...over} />
    </MemoryRouter>,
  )

describe('the tiles', () => {
  it('open Reels, the map itself and a weekly edition, each in the same tab', () => {
    const html = draw()
    const links = [...html.matchAll(/<a [^>]*data-testid="home-tile-[^>]*>/g)].map((m) => [/data-testid="([^"]+)"/.exec(m[0])![1], /href="([^"]+)"/.exec(m[0])![1]])
    expect(links).toEqual([
      ['home-tile-reels', '/reels'],
      ['home-tile-maps', mapsEntryHref(null)],
      ['home-tile-weekly', '/this-week/otherton_0100002/2026-12-07'],
    ])
    expect(mapsEntryHref(null)).toBe('/data-explorer/map/us/2024/median_household_income?meeting=data-centers')
    expect(html).not.toMatch(/<a [^>]*data-testid="home-tile-[^>]*target=/)
  })

  it('open the map on the reader’s own state once a town is saved, and on the whole country before (#5597)', () => {
    const maps = (html: string) => /<a [^>]*data-testid="home-tile-maps"[^>]*>/.exec(html)![0]
    expect(maps(draw({ saved: { state: 'AL' } }))).toContain(`href="${mapsEntryHref({ state: 'AL' }).replace(/&/g, '&amp;')}"`)
    expect(maps(draw({ saved: null }))).toContain(`href="${mapsEntryHref(null)}"`)
  })

  it('show the count the API gave, and none while it loads', () => {
    expect(draw()).toContain('2,325 clips from public meetings')
    const waiting = draw({ clips: null, clipVideoId: null })
    expect(waiting).toContain('home-tile-reels')
    expect(waiting).not.toContain('clips from public meetings')
  })

  it('for a reader with no town, show a fixed picture of a commission, never the newest clip’s', () => {
    const html = draw({ short: true, weekly: null })
    expect(html).toContain('/vi/H42Oi6OEAEQ/')
    expect(html).not.toContain('abcdefghijk')
    expect(html).toContain('aria-label="Reels and Maps"')
    expect(draw()).toContain('/vi/abcdefghijk/')
  })

  it('leave out a page with nothing to show: no clips, no edition', () => {
    expect(draw({ clips: 0, clipVideoId: null })).not.toContain('home-tile-reels')
    expect(draw({ weekly: null })).not.toContain('home-tile-weekly')
    expect(draw({ clips: 0, clipVideoId: null, weekly: null })).toContain('home-tile-maps')
  })

  it('say when the weekly email’s picture is an AI illustration, and don’t when it is the town’s own photo', () => {
    // The credit names the one tile it is about: the Reels tile beside it is a real meeting (#5552).
    expect(draw()).toContain('Weekly email picture: <a')
    expect(draw()).toMatch(/>AI illustration<\/a>/)
    expect(draw()).not.toContain('Pictures:')
    const photo = { image_url: 'https://example.org/testville.jpg' } as NonNullable<View['photo']>
    const own = draw({ photo })
    expect(own).toContain('https://example.org/testville.jpg')
    expect(own).not.toContain('AI illustration')
    expect(draw({ weekly: null })).not.toContain('AI illustration')
  })
})

describe('where the weekly email tile goes', () => {
  it('is the town’s own edition when it has one', () => {
    expect(weeklyTile(town, town.id, true, sample)).toEqual({ to: '/this-week/testville_0100001', words: 'See this week’s edition for Testville' })
  })

  it('is a sample, named by its place, for a reader with no town or a town with no edition yet (#5489)', () => {
    const want = { to: '/this-week/otherton_0100002/2026-12-07', words: 'See a sample: Otherton, Alabama' }
    expect(weeklyTile(null, undefined, false, sample)).toEqual(want)
    expect(weeklyTile(town, town.id, false, sample)).toEqual(want)
  })

  it('needs a place and a week: half an answer is no tile', () => {
    expect(weeklySample(undefined)).toBeNull()
    expect(weeklySample(none)).toBeNull()
    expect(weeklySample({ ...sample, week_start: null })).toBeNull()
    expect(weeklySample({ ...sample, jurisdiction_id: null })).toBeNull()
    expect(weeklySample({ ...sample, display_name: null })?.words).toBe('See a sample')
  })

  it('asks for a sample only when the town has no edition of its own', () => {
    const asked = (editions?: number) => {
      const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
      if (editions !== undefined) qc.setQueryData(['editions', 'list', town.id], { editions: Array.from({ length: editions }, () => ({ week_start: '2026-12-07' })) })
      qc.setQueryData(['editions', 'sample'], sample)
      const html = renderToStaticMarkup(
        <QueryClientProvider client={qc}>
          <MemoryRouter>
            <HomeTiles town={town} placeId={town.id} photo={null} />
          </MemoryRouter>
        </QueryClientProvider>,
      )
      return /data-testid="home-tile-weekly"[^>]*href="([^"]+)"|href="([^"]+)"[^>]*data-testid="home-tile-weekly"/.exec(html)?.slice(1).find(Boolean)
    }
    expect(asked(2)).toBe('/this-week/testville_0100001')
    expect(asked(0)).toBe('/this-week/otherton_0100002/2026-12-07')
  })
})
