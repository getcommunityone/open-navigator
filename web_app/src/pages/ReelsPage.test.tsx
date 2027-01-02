// @vitest-environment node
// Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fetchReels, fetchReelsNear, type ReelClip, type ReelLevel } from '../api/reels'
import ReelDetails from '../components/reels/ReelDetails'
import ReelStage from '../components/reels/ReelStage'
import { feedQuery, followQuery, joinOwnPages, nearBlockQuery, useReels, type ReelSource } from '../components/reels/useReels'
import { myReelSources, reelFromClip, startsOnBlock } from '../utils/reels'
import { neighborhoodKey } from '../lib/myNeighborhood'
import { routeMeta } from '../utils/routeMeta'
import ReelsPage from './ReelsPage'

const reader = vi.hoisted(() => ({ signedIn: false, follows: [] as unknown[], pending: false, failed: false }))
vi.mock('../api/reels', () => ({ fetchReels: vi.fn(), fetchReelsNear: vi.fn() }))
vi.mock('../components/feed/useReaderFollows', () => ({ useReaderFollows: () => reader }))
const account = vi.hoisted(() => ({ user: null as unknown, login: () => {} }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => account }))
const saved = vi.hoisted(() => ({ location: null as unknown }))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => saved }))
vi.mock('../hooks/useOfferedProviders', () => ({ useOfferedProviders: () => [] }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))
vi.mock('../instrumentation', () => ({ tracer: { startSpan: () => ({ end: () => {} }) } }))

const clip: ReelClip = {
  reel_id: 'd1', kind: 'decision', event_decision_id: 'd1', event_meeting_id: 5, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50,
  headline: 'Council approves a test item', outcome: 'Approved', vote_yes: 4, vote_no: 1, jurisdiction_id: 'testville_1',
  jurisdiction_name: 'Testville city', state_code: 'AL', body_name: 'City Council', meeting_date: null,
}
const list = (items: ReelClip[]) => ({ items, total: items.length, kinds: [], limit: 12, offset: 0 })

const wrap = (qc: QueryClient, url: string, node: React.ReactNode) =>
  renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
const draw = (over: Partial<ReelClip> = {}, playing = false) =>
  wrap(new QueryClient(), '/reels', <ReelStage reel={reelFromClip({ ...clip, ...over })!} playing={playing} following={false} onPlay={() => {}} onAction={() => {}} onMap={() => {}} />)

/** What Details holds for the clip, given a Follow only when the record names its town, as the card does. */
const sheet = (over: Partial<ReelClip> = {}) => {
  const reel = reelFromClip({ ...clip, ...over })!
  return wrap(new QueryClient(), '/reels', <ReelDetails reel={reel} onFollow={reel.jurisdictionId ? () => {} : undefined} onClose={() => {}} onSkip={() => {}} />)
}

/** The Following tab with the given follows, each already answered with `items`. */
async function following(follows: (ReelSource & { label?: string; place_type?: string })[], items: ReelClip[] = []) {
  reader.signedIn = true
  reader.follows = follows
  vi.mocked(fetchReels).mockResolvedValue(list(items))
  const qc = new QueryClient()
  for (const f of follows) await qc.prefetchQuery(followQuery(f))
  return wrap(qc, '/reels?tab=following', <ReelsPage />)
}

beforeEach(() => {
  Object.assign(reader, { signedIn: false, follows: [], pending: false, failed: false })
  saved.location = null
  account.user = null
  vi.mocked(fetchReels).mockReset()
  vi.mocked(fetchReelsNear).mockReset()
})

describe('the Topic map’s buttons (#5525)', () => {
  it('offers Map, Officials and Topics in one row, and Timeline at the top, still or playing (#5787)', () => {
    for (const html of [draw(), draw({}, true)]) {
      const row = html.slice(html.indexOf('reel-map-buttons'), html.indexOf('Prev: the clip before'))
      expect(row.match(/<\/svg>[A-Z][a-z]+<\/button>/g)?.map((b) => b.slice(6, -9))).toEqual(['Map', 'Officials', 'Topics'])
      expect(html.indexOf('reel-timeline')).toBeGreaterThan(-1)
      expect(html.indexOf('reel-timeline')).toBeLessThan(html.indexOf('reel-words'))
    }
  })
})

describe('/reels', () => {
  it('is a route with its own title', () => {
    expect(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8')).toContain('path="/reels"')
    expect(routeMeta('/reels').page).toBe('Reels')
  })
  it('shows a served clip with its place, body, its number in the list and a headline that opens the decision', async () => {
    vi.mocked(fetchReels).mockResolvedValue({ ...list([clip]), total: 2325 })
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(feedQuery)
    const html = wrap(qc, '/reels', <ReelsPage />)
    expect(fetchReels).toHaveBeenCalledWith({ limit: 12, offset: 0 })
    expect(html).toContain('Testville, AL')
    expect(html).toContain('City Council')
    expect(html).toMatch(/<h2[^>]*><a[^>]*href="\/decisions\/d1"[^>]*>Council approves a test item<\/a><\/h2>/)
    // The headline is ours, and the card says so.
    expect(html).toContain('City Council · Summary')
    expect(html).toContain('>1 of 2,325<')
  })
  it('shows the outcome, with a tally only when both counts are recorded', () => {
    expect(draw()).toContain('aria-label="Outcome: Approved, 4 to 1"')
    expect(draw()).toContain('4–1')
    const one = draw({ vote_no: null })
    expect(one).toContain('aria-label="Outcome: Approved"')
    expect(one).not.toContain('4–')
    expect(draw({ outcome: null })).not.toContain('reel-outcome')
  })
  it('loads no player until Play, then plays the clip’s start to end', () => {
    expect(draw()).not.toContain('<iframe')
    expect(draw({}, true)).toContain('start=10&amp;end=50')
  })
  it('follows the clip’s town, and says that turns its weekly email on', () => {
    const html = sheet()
    expect(html).toContain('aria-label="Follow Testville"')
    expect(html).toContain('Following Testville turns on its weekly email')
  })
  it('has no follow button, and no weekly email line, for a clip with no town id', () => {
    const html = sheet({ jurisdiction_id: null })
    expect(html).toContain('aria-label="Save: ')
    expect(html).not.toContain('Follow Testville')
    expect(html).not.toContain('turns on its weekly email')
  })
  it('asks a reader with no town and no follows to choose a town on the My town tab, with a button', async () => {
    const words = 'Choose your town, or follow one, to fill this tab.'
    expect(wrap(new QueryClient(), '/reels?tab=following', <ReelsPage />)).toContain(words)
    const html = await following([])
    expect(html).toContain(words)
    expect(html).toContain('>Choose your town</button>')
  })
  it('says so when the followed towns and topics have no clips', async () => {
    const html = await following([{ target_type: 'place', target_id: 'testville_1' }, { target_type: 'topic', target_id: 'test-topic' }])
    expect(html).toContain('No clips yet from your towns and topics.')
    expect(fetchReels).toHaveBeenCalledWith({ place: 'testville_1', limit: 12, offset: 0 })
    expect(fetchReels).toHaveBeenCalledWith({ topic: 'test-topic', limit: 12, offset: 0 })
  })
  it('takes an unknown followed topic as no clips, and any other failure as a failure', async () => {
    vi.mocked(fetchReels).mockRejectedValue({ response: { status: 404 } })
    await expect(followQuery({ target_type: 'topic', target_id: 'gone' }).queryFn()).resolves.toMatchObject({ items: [], total: 0 })
    vi.mocked(fetchReels).mockRejectedValue({ response: { status: 503 } })
    await expect(followQuery({ target_type: 'topic', target_id: 'gone' }).queryFn()).rejects.toBeTruthy()
  })
})

describe('the full card (#5520)', () => {
  it('fills the card with the recording’s still before Play, and covers nothing once the player shows', () => {
    expect(draw()).toContain('data-testid="reel-still"')
    const playing = draw({}, true)
    expect(playing).not.toContain('reel-still')
    expect(playing).not.toContain('Play clip from')
  })
  it('has Previous, Details and Next, and Previous is off on the first clip', () => {
    const html = draw()
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*aria-label="Prev: the clip before"/)
    expect(html).toMatch(/<button[^>]*aria-haspopup="dialog"[^>]*>Details<\/button>/)
    expect(html).toContain('aria-label="Next clip"')
    expect(html).not.toMatch(/<button[^>]*disabled=""[^>]*aria-label="Next clip"/)
  })
  it('shows no number for a list with no total', () => {
    expect(draw()).not.toContain('reel-position')
  })
  it('leaves out what the record lacks', () => {
    const html = draw({ body_name: null, jurisdiction_name: null, state_code: null })
    expect(html).not.toMatch(/null|undefined/)
    expect(html).toContain('>Summary</p>')
  })
  it('has the whole phone screen: no search box or town button above it there', () => {
    const css = readFileSync(new URL('../components/PhoneNav.css', import.meta.url), 'utf8')
    const phone = css.slice(css.lastIndexOf('@media (max-width: 767px)'))
    expect(phone).toMatch(/body:has\(\[data-reels\]\) \.site-header \.sh-top > :not\(\.phone-nav\) \{\s*display: none;/)
  })
})

describe('Details on a clip (#5520)', () => {
  const sheet = (over: Partial<ReelClip> = {}) =>
    wrap(new QueryClient(), '/reels', <ReelDetails reel={reelFromClip({ ...clip, meeting_date: '2026-01-02', ...over })!} onClose={() => {}} onSkip={() => {}} />)
  it('holds the rest of the record: the meeting from this moment, the decision, the town, the vote and the length', () => {
    const html = sheet()
    expect(html).toContain('role="dialog"')
    expect(html).toContain('href="/meetings/5?t=10"')
    expect(html).toContain('href="/decisions/d1"')
    expect(html).toMatch(/href="\/jurisdiction\/testville_1"[^>]*>More from Testville/)
    expect(html).toContain('City Council · Approved 4–1')
    expect(html).toContain('This clip is 40 seconds, from')
    expect(html).toContain('Summary of what the meeting decided.')
  })
  it('keeps Share and skipping, and says we take no position', () => {
    const html = sheet()
    expect(html).toContain('Share</button>')
    expect(html).toContain('Not for me</button>')
    expect(html).toContain('data-neutral-line')
  })
  it('has no town link, and no empty words, for a clip whose record names no town', () => {
    const html = sheet({ jurisdiction_id: null, body_name: null, outcome: null })
    expect(html).not.toContain('More from')
    expect(html).not.toMatch(/null|undefined/)
  })
})

/** The words in the tabs' place, which only a reader with a town has. */
const scopeOf = (html: string) => /data-testid="reels-scope"[^>]*>([^<]*)</.exec(html)?.[1]
const tabs = (html: string) => Array.from(html.matchAll(/<a[^>]*href="(\/reels[^"]*)"[^>]*>([^<]*)<\/a>/g)).map((m) => [m[1], m[2]])
const city = (id: string, label: string) => ({ target_type: 'place' as const, target_id: id, label, place_type: 'city' })

describe('a reader with no town keeps the two tabs (#5520)', () => {
  it('names the tab for a town to choose, or for topics; each with its own address', async () => {
    expect(tabs(await following([]))).toEqual([['/reels?tab=following', 'My town'], ['/reels?tab=national', 'National']])
    expect(tabs(await following([{ target_type: 'topic', target_id: 'test-topic' }]))[0]![1]).toBe('My topics')
  })
  it('is on National by default, with no words and no way back', async () => {
    vi.mocked(fetchReels).mockResolvedValue(list([clip]))
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(feedQuery)
    for (const url of ['/reels', '/reels?tab=national']) {
      const html = wrap(qc, url, <ReelsPage />)
      expect(/aria-current="true"[^>]*>([^<]*)</.exec(html)?.[1]).toBe('National')
      expect(html).not.toContain('reels-scope')
      expect(html).not.toContain('Back to')
    }
  })
})

/** The pills in order, the one that is on with a star. */
const pillsOf = (html: string) =>
  [...(/data-testid="town-pills".*?<\/div>/.exec(html)?.[0] ?? '').matchAll(/aria-pressed="(true|false)"[^>]*>([^<]*)</g)].map(([, on, name]) => `${name}${on === 'true' ? '*' : ''}`)

describe('a reader with a town has its name in the tabs’ place (#5637)', () => {
  it('names one town; with two or more, has a pill for each and one for all, which is on (#5710)', async () => {
    const one = await following([city('a_0100001', 'Atown')])
    // Signed in, My block is beside it (#5624).
    expect(pillsOf(one)).toEqual(['My block', 'Atown, AL*'])
    expect(tabs(one)).toEqual([])
    expect(one).toContain('aria-label="Search reels"')
    const two = await following([city('a_0100001', 'Atown'), city('b_0100002', 'Btown')])
    expect(pillsOf(two)).toEqual(['My block', 'All my towns*', 'Atown, AL', 'Btown, AL'])
    expect(scopeOf(two)).toBeUndefined()
  })
  it('says the followed topics and other places too, since their clips play there', async () => {
    expect(pillsOf(await following([city('a_0100001', 'Atown'), { target_type: 'topic', target_id: 'test-topic' }]))).toEqual(['My block', 'My town and topics*', 'Atown, AL'])
    // A school district followed is no second town: the menu's rule (#5524).
    expect(pillsOf(await following([city('a_0100001', 'Atown'), { target_type: 'place', target_id: 'a_public_schools_0100030', label: 'A School District', place_type: 'school_district' }]))).toEqual(['My block', 'All my places*', 'Atown, AL', 'A School District, AL'])
  })
  it('counts the reader’s own town with the ones they follow, as the menu does', async () => {
    saved.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_0100001' }
    expect(pillsOf(await following([city('b_0100002', 'B')]))).toEqual(['My block', 'All my towns*', 'Testville, AL', 'B, AL'])
    expect(pillsOf(await following([city('testville_0100001', 'Testville')]))).toEqual(['My block', 'Testville, AL*'])
  })
  it('plays the reader’s own town with no follow and no sign-in', async () => {
    saved.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_1' }
    vi.mocked(fetchReels).mockResolvedValue(list([clip]))
    const qc = new QueryClient()
    await qc.prefetchQuery(followQuery({ target_type: 'place', target_id: 'testville_1' }))
    const html = wrap(qc, '/reels?tab=following', <ReelsPage />)
    expect(fetchReels).toHaveBeenCalledWith({ place: 'testville_1', limit: 12, offset: 0 })
    expect(html).toContain('Council approves a test item')
    expect(html).toMatch(/data-testid="reels-scope"[^>]*>Testville, AL</)
    expect(html).not.toContain('My block')
  })
})

/** Clips near home, from `level`, with every area's count. */
const nearList = (level: ReelLevel | null, totals: Partial<Record<ReelLevel, number>>) => ({
  ...list(level ? [clip] : []),
  level,
  levels: Object.entries(totals).map(([l, total]) => ({ level: l as ReelLevel, total })),
})
/** The areas in order: the one shown with a star, one with no clip in brackets. */
const levelsOf = (html: string) =>
  [...(/data-testid="block-levels".*?<\/div>/.exec(html)?.[0] ?? '').matchAll(/<button[^>]*aria-pressed="(true|false)"([^>]*)><span[^>]*>([^<]*)<\/span><span[^>]*>([^<]*)</g)].map(
    ([, on, rest, name, total]) => (/ disabled=/.test(rest!) ? `(${name} ${total})` : `${name} ${total}${on === 'true' ? '*' : ''}`),
  )

describe('Reels near your block (#5580)', () => {
  it('sends the block in the body alone, says which area the clips are from, and never writes the block on the page', async () => {
    const near = { block: '011250101001002', place: 'testville_1', placeName: 'Testville' }
    vi.mocked(fetchReelsNear).mockResolvedValue(nearList('tract', { block: 0, block_group: 0, tract: 1, zip: 4, place: 25 }))
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(nearBlockQuery(near))
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/reels', state: { nearBlock: near } }]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(fetchReelsNear).toHaveBeenCalledWith({ block: '011250101001002', block_group: undefined, place: 'testville_1', level: undefined, limit: 12, offset: 0 })
    expect(fetchReels).not.toHaveBeenCalled()
    expect(html).toContain('1 clip in your neighborhood. None on your block yet.')
    expect(levelsOf(html)).toEqual(['(Block 0)', 'Neighborhood 1*', 'ZIP code 4', 'Testville 25'])
    expect(html).toContain('Show all')
    expect(html).not.toContain('011250101001002')
  })
})

describe('My block, signed out (#6101)', () => {
  const near = { blockGroup: '011250101001', place: 'testville_1', placeName: 'Testville' }
  const page = async (state: unknown) => {
    vi.mocked(fetchReels).mockResolvedValue(list([clip]))
    vi.mocked(fetchReelsNear).mockResolvedValue(nearList('block_group', { block_group: 1 }))
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(nearBlockQuery(near))
    vi.mocked(fetchReelsNear).mockClear()
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/reels', state }]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  }
  it('has no button, with a town and without one', async () => {
    expect(await page(null)).not.toContain('My block')
    saved.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_1' }
    expect(await page(null)).not.toContain('My block')
  })
  it('shows nothing of the account’s neighborhood that the browser’s history still holds', async () => {
    const html = await page({ nearBlock: { ...near, saved: true } })
    expect(html).not.toContain('in your neighborhood')
    expect(html).not.toContain('block-levels')
    expect(html).not.toContain('My block')
  })
  it('keeps a one-time look the reader asked for, with no My block button', async () => {
    const html = await page({ nearBlock: near })
    expect(html).toContain('1 clip in your neighborhood')
    expect(html).not.toContain('My block')
  })
})

describe('My block, signed in (#5624)', () => {
  const near = { blockGroup: '011250101001', place: 'testville_1', placeName: 'Testville' }
  async function page(state: { nearBlock: typeof near & { level?: ReelLevel } } | null, answer = nearList('tract', { block_group: 0, tract: 1, zip: 4, place: 25 }), search = '', area: unknown = { following: true, block_group_geoid: near.blockGroup, near: { governing: { jurisdiction_id: near.place, name: near.placeName } } }) {
    Object.assign(reader, { signedIn: true })
    account.user = { id: 7 }
    saved.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_1' }
    const qc = new QueryClient()
    if (area) qc.setQueryData(neighborhoodKey(7, 'none'), area)
    vi.mocked(fetchReels).mockResolvedValue(list([clip]))
    vi.mocked(fetchReelsNear).mockResolvedValue(answer)
    await qc.prefetchQuery(followQuery({ target_type: 'place', target_id: 'testville_1' }))
    await qc.prefetchInfiniteQuery(nearBlockQuery(state?.nearBlock ?? near))
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/reels', search, state }]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  }

  // Owner, 2027-01-02: "my block is supposed to be the default location when signed in".
  it('is where plain Reels opens, with the town one press away and no National (#6103)', async () => {
    const html = await page(null)
    expect(pillsOf(html)).toEqual(['My block*', 'Testville, AL'])
    expect(html).toContain('1 clip in your neighborhood')
    expect(html).not.toContain(near.blockGroup)
    expect(html).not.toMatch(/National/)
  })
  it('gives way to what the address names: the towns’ list, a town, everyone’s, or one clip (#6103)', async () => {
    for (const search of ['?tab=following', '?reel=d1']) {
      const html = await page(null, undefined, search)
      expect(pillsOf(html)).toEqual(['My block', 'Testville, AL*'])
      expect(levelsOf(html)).toEqual([])
    }
    // Back from everyone's clips is the towns' own address, or it would open My block.
    expect(await page(null, undefined, '?tab=national')).toMatch(/href="\/reels\?tab=following"[^>]*>Back to Testville</)
  })
  it('is the town’s with no neighborhood saved, and neither list while the saved one is read (#6103)', async () => {
    expect(pillsOf(await page(null, undefined, '', { following: false, block_group_geoid: null, near: null }))).toEqual(['My block', 'Testville, AL*'])
    const reading = await page(null, undefined, '', null)
    expect(pillsOf(reading)).toEqual([])
    expect(reading).not.toContain('Council approves a test item')
  })
  it('its rule: signed in, and nothing else asked for (#6103)', () => {
    const plain = { signedIn: true, choice: false, tab: null, clip: false }
    expect(startsOnBlock(plain)).toBe(true)
    for (const other of [{ signedIn: false }, { choice: true }, { tab: 'national' }, { tab: 'following' }, { clip: true }]) expect(startsOnBlock({ ...plain, ...other })).toBe(false)
  })
  it('pressing All my towns opens an address My block doesn’t take back (#6103)', () => {
    const src = readFileSync(new URL('./ReelsPage.tsx', import.meta.url), 'utf8')
    expect(src).toContain("const myTowns = savedBlock ? MY_TOWNS_REELS : '/reels'")
    expect(src).toContain('choiceParams({ kind: \'place\', value: id })}` : myTowns,')
  })
  it('zooms out from the neighborhood to the ZIP code and the town, and never writes the area on the page', async () => {
    const html = await page({ nearBlock: near })
    expect(pillsOf(html)).toEqual(['My block*', 'Testville, AL'])
    expect(levelsOf(html)).toEqual(['Neighborhood 1*', 'ZIP code 4', 'Testville 25'])
    expect(html).toContain('1 clip in your neighborhood')
    expect(html).not.toContain('Show all')
    expect(html).not.toContain(near.blockGroup)
    expect(html).not.toMatch(/block group|tract/i)
  })
  it('links to what is around the reader, also with no clip near them', async () => {
    const link = /<a [^>]*href="\/near-home"[^>]*>See what is around you<\/a>/
    expect(await page({ nearBlock: near })).toMatch(link)
    const none = { ...nearList('place', { block_group: 0, tract: 0, zip: 0, place: 0 }), items: [], total: 0 }
    const html = await page({ nearBlock: near }, none)
    expect(html).toMatch(link)
    expect(html).not.toContain(near.blockGroup)
    expect(await page(null, undefined, '?tab=following')).not.toMatch(link)
  })
  it('says why when it widened by itself, and only the count when the reader picked the area', async () => {
    const wide = nearList('zip', { block_group: 0, tract: 0, zip: 1, place: 25 })
    expect(await page({ nearBlock: near }, wide)).toContain('1 clip in your ZIP code. None in your neighborhood yet.')
    const picked = await page({ nearBlock: { ...near, level: 'zip' } }, wide)
    expect(picked).toContain('1 clip in your ZIP code')
    expect(picked).not.toContain('None in')
    expect(fetchReelsNear).toHaveBeenLastCalledWith(expect.objectContaining({ block_group: near.blockGroup, level: 'zip' }))
  })
})

describe('where /reels opens (#5637)', () => {
  const home = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_1' }
  const national: ReelClip = { ...clip, reel_id: 'n1', event_decision_id: 'n1', headline: 'A test item from elsewhere', jurisdiction_id: 'farville_1', jurisdiction_name: 'Farville city' }

  /** The page at `url` with everyone's clips and the reader's town both answered; the town holds `items`. */
  async function at(url: string | { pathname: string; search: string; state: unknown }, items: ReelClip[] = [clip], total = items.length) {
    saved.location = home
    const qc = new QueryClient()
    vi.mocked(fetchReels).mockResolvedValue({ items, total, kinds: [], limit: 12, offset: 0 })
    await qc.prefetchQuery(followQuery({ target_type: 'place', target_id: 'testville_1' }))
    vi.mocked(fetchReels).mockResolvedValue({ ...list([national]), total: 2325 })
    await qc.prefetchInfiniteQuery(feedQuery)
    qc.setQueryData(['reels', 'overview'], { kinds: ['decision', 'topic'], total: 2325, places: [], meetings: 9, first_date: null, latest_date: null, themes: [], topics: [], towns: [{ jurisdiction_id: 'testville_1', jurisdiction_name: 'Testville', moments: 106 }] })
    qc.setQueryData(['reels', 'choice', 'place', 'testville_1'], { pages: [{ items, total: 106, kinds: [], limit: 12, offset: 0 }], pageParams: [0] })
    return renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[url]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  }

  it('opens on the reader’s town, with its count', async () => {
    const html = await at('/reels', [clip], 106)
    expect(scopeOf(html)).toBe('Testville, AL')
    expect(html).toContain('Council approves a test item')
    expect(html).toContain('>1 of 106<')
    expect(html).not.toContain('Back to')
    expect(html).not.toContain('everywhere')
  })
  it('keeps the old link to everyone’s list, which reads “Everywhere” and has a way back to the town', async () => {
    const html = await at('/reels?tab=national')
    expect(scopeOf(html)).toBe('Everywhere')
    expect(html).toContain('A test item from elsewhere')
    expect(tabs(html)).toEqual([['/reels', 'Back to Testville']])
    // The address it goes back to is the town's list.
    expect(scopeOf(await at('/reels'))).toBe('Testville, AL')
  })
  it('shows everyone’s clips with a note when the town has none, and its own message at its own address', async () => {
    const html = await at('/reels', [])
    expect(scopeOf(html)).toBe('Everywhere')
    expect(html).toContain('No clips from Testville, AL yet. These are from everywhere.')
    expect(html).toContain('A test item from elsewhere')
    expect(html).not.toContain('Back to')
    expect(html).not.toContain('My block')
    const own = await at('/reels?tab=following', [])
    expect(scopeOf(own)).toBe('Testville, AL')
    expect(own).toContain('No clips yet from your towns and topics.')
    expect(own).not.toContain('from everywhere')
  })
  it('says “National” nowhere to a reader with a town', async () => {
    const near = { pathname: '/reels', search: '', state: { nearBlock: { block: '011250101001002' } } }
    const search = { pathname: '/reels', search: '', state: { search: true } }
    for (const [url, items] of [['/reels', [clip]], ['/reels?tab=following', [clip]], ['/reels?tab=national', [clip]], ['/reels', []], ['/reels?tab=following', []], [near, [clip]], [search, [clip]]] as const) {
      const html = await at(url, [...items])
      expect(html).not.toMatch(/National/)
    }
  })
  it('never asks a reader with a town to choose one, even for a town we hold no record of', async () => {
    saved.location = { state: 'AL', city: 'Nowhere', county: '' }
    const qc = new QueryClient()
    qc.setQueryData(['place', 'by-name', 'AL', 'Nowhere'], null)
    const html = wrap(qc, '/reels?tab=following', <ReelsPage />)
    expect(scopeOf(html)).toBe('Nowhere, AL')
    expect(html).toContain('No clips from Nowhere, AL yet.')
    expect(html).not.toContain('Choose your town')
    expect(html).not.toContain('this tab')
    expect(wrap(qc, '/reels', <ReelsPage />)).toContain('No clips from Nowhere, AL yet. These are from everywhere.')
  })
  it('opens the search on the reader’s own town, with everyone’s clips one press away and their number (#5834)', async () => {
    const html = await at({ pathname: '/reels', search: '', state: { search: true } })
    const button = (id: string) => new RegExp(`<button[^>]*data-testid="${id}"[^>]*>(.*?)</button>`).exec(html)!
    const said = (s: string) => s.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim()
    expect(said(button('reels-town')[1]!)).toBe('Testville, AL 106 clips')
    expect(button('reels-town')[0]).toContain('aria-pressed="true"')
    expect(said(button('reels-everywhere')[1]!)).toBe('Clips from everywhere 2,325 clips')
    expect(button('reels-everywhere')[0]).toContain('aria-pressed="false"')
    expect(html).toContain('Council approves a test item')
    expect(html).not.toContain('A test item from elsewhere')
  })
  it('has no such entry for a reader with no town', async () => {
    vi.mocked(fetchReels).mockResolvedValue({ ...list([national]), total: 2325 })
    const qc = new QueryClient()
    await qc.prefetchInfiniteQuery(feedQuery)
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[{ pathname: '/reels', state: { search: true } }]}>
          <ReelsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).not.toContain('reels-everywhere')
    expect(html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ')).toContain('Everywhere 2,325 clips')
  })
  it('does not take a failed load as no clips', async () => {
    saved.location = home
    vi.mocked(fetchReels).mockRejectedValue(new Error('down'))
    const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
    await qc.prefetchQuery({ ...followQuery({ target_type: 'place', target_id: 'testville_1' }), retry: false })
    const html = wrap(qc, '/reels', <ReelsPage />)
    expect(html).toContain('Clips could not be loaded right now.')
    expect(html).not.toContain('from everywhere')
  })
  it('plays the clip pressed on the strip first, when the list’s first page doesn’t have it', async () => {
    const opened = reelFromClip({ ...clip, reel_id: 'far', event_decision_id: 'far', headline: 'The item pressed on Home' })!
    const html = await at({ pathname: '/reels', search: '?tab=national&reel=far', state: { opened } })
    expect(html).toContain('The item pressed on Home')
    expect(html).not.toContain('A test item from elsewhere')
  })
  it('keeps the clips near the reader’s block ahead of their town', async () => {
    const html = await at({ pathname: '/reels', search: '', state: { nearBlock: { block: '011250101001002' } } })
    // The words say where the clips are from, with the way back to the town.
    expect(scopeOf(html)).toBe('Near you')
    expect(html).toContain('Back to Testville')
    expect(fetchReels).not.toHaveBeenCalledWith(expect.objectContaining({ place: 'farville_1' }))
  })
})

describe('the reader’s own list past one page (#5637)', () => {
  const page = (...ids: string[]) => list(ids.map((id) => ({ ...clip, reel_id: id, event_decision_id: id })))
  it('takes turns page by page, so a page that arrives moves nothing already there', () => {
    const first = joinOwnPages([[page('a1', 'a2')], [page('b1')]]).map((r) => r.id)
    const both = joinOwnPages([[page('a1', 'a2'), page('a3')], [page('b1'), page('b2', 'a1')]]).map((r) => r.id)
    expect(first).toEqual(['a1', 'b1', 'a2'])
    expect(both).toEqual(['a1', 'b1', 'a2', 'a3', 'b2'])
  })
  describe('the reader’s towns come before clips from elsewhere on their topics (#5775)', () => {
    const town = { target_type: 'place' as const, target_id: 'testville_1' }
    const topic = { target_type: 'topic' as const, target_id: 'test-topic' }
    const from = (id: string, headline: string): ReelClip => ({ ...clip, reel_id: id, event_decision_id: id, headline })
    /** The page with the town's and the topic's lists in, the topic followed first; `total` is how many clips the town has. */
    const draw = async (townClips: ReelClip[], total: number) => {
      Object.assign(reader, { signedIn: true, follows: [topic, town] })
      vi.mocked(fetchReels).mockImplementation(async (q) => (q?.topic ? list([from('t1', 'A topic clip from elsewhere')]) : { ...list(townClips), total }))
      const qc = new QueryClient()
      for (const f of [topic, town]) await qc.prefetchQuery(followQuery(f))
      const Heads = () => {
        const { reels, hasMore } = useReels([topic, town])
        return <p>{reels.map((r) => r.id).join()}{hasMore && ' and more'}</p>
      }
      return wrap(qc, '/reels', <Heads />)
    }
    it('plays every town clip first, then the topics’', async () => {
      expect(await draw([from('a1', 'One'), from('a2', 'Two')], 2)).toBe('<p>a1,a2,t1</p>')
    })
    it('shows no topic clip while the town has more to load', async () => {
      expect(await draw([from('a1', 'One')], 30)).toBe('<p>a1 and more</p>')
    })
    it('plays the topics’ clips when the towns have none', async () => {
      expect(await draw([], 0)).toBe('<p>t1</p>')
    })
  })
  it('gives no total when a followed topic is in the list, and asks for no followed state', async () => {
    const html = await following([{ target_type: 'place', target_id: 'testville_1' }, { target_type: 'topic', target_id: 'test-topic' }], [clip])
    expect(html).not.toContain('reel-position')
    expect(myReelSources([], [{ target_type: 'place', target_id: 'al', place_type: 'state' }])).toEqual([])
  })
})
