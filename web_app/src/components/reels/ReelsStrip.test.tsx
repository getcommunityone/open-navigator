import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ReelsStrip, { ReelsStripView, STRIP_ASKS, STRIP_CLIPS, STRIP_SCOPE, clipOutcome, reelsAllLabel, stripIsNational, stripQuery, stripState, variedClips } from './ReelsStrip'
import { followQuery } from './useReels'
import { fetchReels, type ReelClip } from '../../api/reels'
import HomeTiles from '../home/HomeTiles'
import type { Reel } from '../../utils/reels'

vi.mock('../../api/reels', () => ({ fetchReels: vi.fn(async () => ({ items: [], total: 0, limit: 40, offset: 0 })) }))

const reader = vi.hoisted(() => ({ signedIn: false, follows: [] as unknown[], pending: false, failed: false }))
vi.mock('../feed/useReaderFollows', () => ({ useReaderFollows: () => reader }))
const saved = vi.hoisted(() => ({ location: null as unknown }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => saved, useSavedLocation: () => saved.location }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: false }) }))

// Test values only: none of this is served.
const reel = (n: number, over: Partial<Reel> = {}): Reel => ({
  id: `d${n}`,
  kind: 'decision',
  meetingId: n,
  topics: [],
  topicMentions: null,
  matchedPhrases: [],
  videoId: `vid0000000${n}`.slice(0, 11),
  player: 'youtube',
  mediaUrl: null,
  start: 10,
  end: 40,
  headline: `Council votes on test item ${n}`,
  outcome: 'Approved',
  voteYes: 4,
  voteNo: 1,
  theme: null,
  summary: null,
  jurisdictionId: 'testville_0100000',
  stateCode: 'AL',
  townName: 'Testville',
  place: 'Testville, AL',
  bodyName: 'Testville City Council',
  date: '2026-12-01',
  meetingUrl: `/meetings/m${n}?t=10`,
  decisionUrl: `/decisions/d${n}`,
  ...over,
})

const draw = (reels: Reel[], total: number | null = 2325, pending = false) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ReelsStripView reels={reels} total={total} pending={pending} />
    </MemoryRouter>,
  )

/** The class of the element that carries a test id, whichever side of the id React wrote it. */
const classOf = (html: string, testId: string) =>
  html.match(new RegExp(`<[^>]*data-testid="${testId}"[^>]*>`))?.[0].match(/class="([^"]*)"/)?.[1] ?? ''

describe('reelsAllLabel', () => {
  it('shows the count the API gave, with a thousands comma', () => {
    expect(reelsAllLabel(2325)).toBe('See all 2,325 clips')
    expect(reelsAllLabel(17)).toBe('See all 17 clips')
  })

  it('shows no number it was not given: never a zero, never a guess', () => {
    expect(reelsAllLabel(null)).toBe('See all')
    expect(reelsAllLabel(0)).toBe('See all')
    expect(reelsAllLabel(1)).toBe('See the clip')
  })
})

describe('variedClips: one long meeting can fill the newest page by itself (#5532)', () => {
  const at = (n: number, place: string) => reel(n, { place })

  it('takes the newest clip of each place first, in the order given', () => {
    const clips = [at(1, 'A'), at(2, 'A'), at(3, 'B'), at(4, 'A'), at(5, 'C'), at(6, 'D'), at(7, 'E')]
    expect(variedClips(clips).map((r) => r.id)).toEqual(['d1', 'd3', 'd5', 'd6'])
  })

  it('fills up with the other clips when there are too few places', () => {
    expect(variedClips([at(1, 'A'), at(2, 'A'), at(3, 'B'), at(4, 'A')]).map((r) => r.id)).toEqual(['d1', 'd3', 'd2', 'd4'])
    expect(variedClips([at(1, 'A')]).map((r) => r.id)).toEqual(['d1'])
    expect(variedClips([])).toEqual([])
  })
})

describe('clipOutcome', () => {
  it('adds the tally only when the record has both counts', () => {
    expect(clipOutcome({ outcome: 'Approved', voteYes: 4, voteNo: 1 })).toBe('Approved 4–1')
    expect(clipOutcome({ outcome: 'Deferred', voteYes: null, voteNo: null })).toBe('Deferred')
    expect(clipOutcome({ outcome: 'Approved', voteYes: 4, voteNo: null })).toBe('Approved')
  })

  it('is null when the record has no outcome: a tally alone is never shown', () => {
    expect(clipOutcome({ outcome: null, voteYes: 4, voteNo: 1 })).toBeNull()
  })
})

describe('the strip of clips in the feed (#5487, #5532)', () => {
  const html = draw(Array.from({ length: 4 }, (_, i) => reel(i + 1)))

  it('is drawn at every width, with its clips and the link to all of them', () => {
    expect(classOf(html, 'home-reels-strip')).not.toBe('')
    expect(classOf(html, 'home-reels-strip')).not.toMatch(/hidden/)
    expect(html.split('href="/reels?reel=').length - 1).toBe(4)
    expect(html).toMatch(/<a[^>]*data-testid="home-reels-all"[^>]*href="\/reels"|<a[^>]*href="\/reels"[^>]*data-testid="home-reels-all"/)
    expect(html).toContain('See all 2,325 clips')
    expect(html).not.toContain('target="_blank"')
    // A finger can hit it (44 px).
    expect(classOf(html, 'home-reels-all')).toContain('min-h-[44px]')
  })

  it('names the national scope beside its count', () => {
    expect(STRIP_SCOPE).toContain('National')
    expect(html).toContain(STRIP_SCOPE)
  })

  it('draws every clip as one link to that clip on Reels, with its still picture and place, named for a screen reader', () => {
    expect(html).toContain('href="/reels?reel=d3"')
    expect(html).toContain('https://i.ytimg.com/vi/vid00000001/hqdefault.jpg')
    // The words on the clip come first in its name (WCAG 2.5.3).
    expect(html).toContain('aria-label="Testville, AL, Clip: Summary: Council votes on test item 3, Approved 4–1"')
    expect(html.split('loading="lazy"').length - 1).toBe(4)
  })

  it('says on each clip what it is about, its result and its date, and names one town once (#5833)', () => {
    for (const words of ['>Council votes on test item 3<', '>Approved 4–1<', '>Dec 1, 2026<', 'Headlines are AI summaries.']) expect(html).toContain(words)
    expect(html).not.toContain('>Testville, AL<')
    expect(draw([reel(1), reel(2, { place: 'Otherton, AL' })])).toMatch(/>Testville, AL · <span[^>]*>Dec 1, 2026</)
  })

  it('names the topic over the picture, and the body where the headline is the topic itself (#6055)', () => {
    const topics = [{ topic_id: 7, name: 'Land use', slug: 'land-use' }] as unknown as Reel['topics']
    const tag = (r: Reel) => draw([r]).match(/data-testid="strip-clip-tag">([^<]*)</)?.[1]
    expect(tag(reel(1, { topics }))).toBe('Land use')
    expect(tag(reel(1, { kind: 'topic', headline: 'Land use', topics, bodyName: 'City Council' }))).toBe('City Council')
    expect(tag(reel(1, { topics: [], bodyName: 'City Council' }))).toBeUndefined()
    // The badge already says it.
    const viral = { ...topics[0]!, name: 'Viral' }
    expect(tag(reel(1, { kind: 'viral', topics: [viral, ...topics] }))).toBe('Land use')
    expect(tag(reel(1, { kind: 'viral', topics: [viral] }))).toBeUndefined()
  })

  it('sets a short headline in capitals and leaves a long one as written', () => {
    const box = (headline: string) => draw([reel(1, { headline })]).match(/class="(box-decoration-clone[^"]*)"/)![1]
    expect(box('Land use')).toContain('uppercase')
    expect(box('Council votes to change the rules for short-term rentals downtown')).not.toContain('uppercase')
  })

  it('leaves out an outcome and a place the record lacks', () => {
    const bare = draw([reel(1, { outcome: null, voteYes: null, voteNo: null, place: '', townName: null })])
    expect(bare).not.toContain('Approved')
    expect(bare).not.toContain('Testville')
    expect(bare).toContain('aria-label="Clip: Summary: Council votes on test item 1"')
  })

  it('keeps its room while the clips load, with no number, so the cards under it don’t move', () => {
    const waiting = draw([], 0, true)
    expect(waiting.split('aspect-[4/5]').length - 1).toBe(STRIP_CLIPS)
    expect(waiting).toContain('See all')
    expect(waiting).not.toMatch(/See all \d/)
  })

  it('draws nothing with no clip: no heading, no empty box, no count', () => {
    expect(draw([], 0)).toBe('')
  })
})

describe('the request', () => {
  // A served clip, as GET /api/reels gives it. Test values only.
  const clip = (n: number): ReelClip => ({
    reel_id: `d${n}`, kind: 'decision', event_decision_id: `d${n}`, event_meeting_id: n, video_id: `abcdefghij${n}`, player: 'youtube', start_seconds: 10, end_seconds: 50,
    headline: `Council votes on test item ${n}`, outcome: 'Approved', vote_yes: 4, vote_no: 1, jurisdiction_id: 'testville_1',
    jurisdiction_name: 'Testville city', state_code: 'AL', state: 'Alabama', body_name: 'City Council', meeting_date: '2026-01-02',
  })
  const page = (client: QueryClient, url = '/') =>
    renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[url]}>
          <ReelsStrip />
          <HomeTiles town={null} placeId={undefined} photo={null} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  const filled = (items: ReelClip[], total: number) => {
    const client = new QueryClient()
    client.setQueryData(stripQuery.queryKey, { items, total, kinds: [], limit: STRIP_ASKS, offset: 0 })
    return client
  }

  it('asks for more clips than it shows, to choose them from different places', async () => {
    await stripQuery.queryFn()
    expect(fetchReels).toHaveBeenCalledWith({ limit: STRIP_ASKS })
    expect(STRIP_ASKS).toBeGreaterThan(STRIP_CLIPS)
  })

  it('the strip and the Reels tile read one answer, so their counts are the same number (#5103)', () => {
    const client = filled([clip(1), clip(2), clip(3)], 2325)
    const html = page(client)
    expect(html.split('href="/reels?reel=').length - 1).toBe(3)
    expect(html).toContain('See all 2,325 clips')
    expect(html).toContain('2,325 clips from public meetings')
    // One key, so one request for the two of them.
    expect(client.getQueryCache().getAll().filter((q) => q.queryKey[0] === 'reels')).toHaveLength(1)
  })

  it('draws neither when the answer has no clip', () => {
    const html = page(filled([], 0))
    expect(html).not.toContain('home-reels-strip')
    expect(html).not.toContain('home-tile-reels')
  })

  it('draws no strip when none of the clips can be played', () => {
    expect(page(filled([{ ...clip(1), end_seconds: 12 }], 1))).not.toContain('home-reels-strip')
  })

  it('after a failed request there is no answer: a total of 0 and no clip, so no strip', () => {
    // A request that has ended with no answer, as a failed load leaves it.
    const failed = stripState({ places: [], own: [], all: { isPending: false } })
    expect(failed).toMatchObject({ reels: [], total: 0, pending: false })
    expect(draw(failed.reels, failed.total, failed.pending)).toBe('')
    // The same call with an answer draws it: the check above is not passing on a missing feature.
    const loaded = stripState({ places: [], own: [], all: { data: { items: [clip(1)], total: 17, kinds: [], limit: STRIP_ASKS, offset: 0 }, isPending: false } })
    expect(draw(loaded.reels, loaded.total)).toContain('See all 17 clips')
  })
})

describe('the reader’s own places (#5637)', () => {
  const clip = (id: string, town: string): ReelClip => ({
    reel_id: id, kind: 'decision', event_decision_id: id, event_meeting_id: 1, video_id: 'abcdefghijk', player: 'youtube', start_seconds: 10, end_seconds: 50, headline: `Test item ${id}`,
    jurisdiction_id: `${town.toLowerCase()}_0100001`, jurisdiction_name: `${town} city`, state_code: 'AL',
  })
  const answer = (items: ReelClip[], total: number, first: string | null = null) => ({ data: { items, total, first_meeting_date: first, kinds: [], limit: 12, offset: 0 }, isPending: false })
  const testville = { id: 'testville_0100001', name: 'Testville, AL', town: true }
  const otherton = { id: 'otherton_0100002', name: 'Otherton, AL', town: true }
  const all = answer([clip('n1', 'Farville')], 2325)

  it('names one town, counts its clips and opens /reels', () => {
    const s = stripState({ places: [testville], own: [answer([clip('a', 'Testville')], 106)], all, hasList: true })
    expect(s).toMatchObject({ label: 'Clips from Testville, AL.', total: 106, allTo: '/reels', from: 'Testville, AL' })
    expect(s.reels.map((r) => r.id)).toEqual(['a'])
  })

  it('takes turns between several towns and adds their totals', () => {
    const s = stripState({ places: [testville, otherton], own: [answer([clip('a1', 'Testville'), clip('a2', 'Testville'), clip('a3', 'Testville')], 100), answer([clip('b1', 'Otherton')], 6)], all })
    expect(s.reels.map((r) => r.id)).toEqual(['a1', 'b1', 'a2', 'a3'])
    expect(s).toMatchObject({ label: 'Clips from your 2 towns.', total: 106 })
    expect(stripState({ places: [testville, { ...otherton, town: false }], own: [answer([], 0), answer([], 0)], all, hasTown: true }).label).toBe('No clips from your 2 places yet. These are from everywhere.')
  })

  it('names only the towns the clips are from, since when, and the one with none (#5833)', () => {
    const s = stripState({ places: [testville, otherton], own: [answer([clip('a', 'Testville')], 163, '2025-01-27'), answer([], 0)], all })
    expect(s).toMatchObject({ label: 'Clips from Testville, AL since January 2025. None yet from Otherton, AL.', total: 163, from: 'Testville, AL' })
    const both = stripState({ places: [testville, otherton], own: [answer([clip('a', 'Testville')], 5, '2025-03-02'), answer([clip('b', 'Otherton')], 2, '2024-06-09')], all })
    expect(both.label).toBe('Clips from your 2 towns since June 2024.')
  })

  it('takes the clips from different meetings before a second one of a meeting (#5833)', () => {
    const of = (id: string, meeting: number) => ({ ...clip(id, 'Testville'), event_meeting_id: meeting })
    const s = stripState({ places: [testville], own: [answer([of('a', 1), of('b', 1), of('c', 2), of('d', 3), of('e', 4)], 5)], all })
    expect(s.reels.map((r) => r.id)).toEqual(['a', 'c', 'd', 'e'])
  })

  it('shows everyone’s clips, and says so in words, when none of the places has one', () => {
    const s = stripState({ places: [testville], own: [answer([], 0)], all, hasList: true, hasTown: true })
    expect(s).toMatchObject({ label: 'No clips from Testville, AL yet. These are from everywhere.', total: 2325, allTo: '/reels?tab=national', from: 'public meetings' })
  })

  it('never says “National” to a reader with a town: “Everywhere” on the National tab, and for a town we hold no record of', () => {
    expect(stripState({ places: [], own: [], all, hasTown: true, hasList: true })).toMatchObject({ label: 'Clips from public meetings · Everywhere', allTo: '/reels?tab=national' })
    expect(stripState({ places: [], own: [], all, hasTown: true, hasList: true, noRecord: 'Nowhere, AL' }).label).toBe('No clips from Nowhere, AL yet. These are from everywhere.')
    // A school district alone is no town: that reader still has the National tab.
    expect(stripState({ places: [{ ...testville, town: false }], own: [answer([], 0)], all }).label).toBe('No clips from Testville, AL yet · National')
  })

  it('names no scope until it knows whether the reader has a town', () => {
    expect(stripState({ places: [], own: [], all, reading: true }).label).toBe('')
    expect(stripState({ places: [], own: [], all }).label).toBe(STRIP_SCOPE)
  })

  it('never takes a failed load as no clips, and shows no sum with a place missing', () => {
    const failed = { isPending: false, isError: true }
    expect(stripState({ places: [testville], own: [failed], all })).toMatchObject({ reels: [], total: 0, pending: false })
    const part = stripState({ places: [testville, otherton], own: [failed, answer([clip('b1', 'Otherton')], 6)], all })
    expect(part).toMatchObject({ total: null, label: 'Clips from your 2 towns.' })
    expect(part.reels).toHaveLength(1)
  })

  it('holds its room, with no label, while the places are being read', () => {
    expect(stripState({ places: [], own: [], all, waiting: true })).toMatchObject({ reels: [], pending: true, label: '' })
  })

  it('is National on the National tab, the national lists and a state’s page', () => {
    for (const q of ['scope=national', 'state=AL', 'feed=latest', 'feed=flags']) expect(stripIsNational(new URLSearchParams(q))).toBe(true)
    for (const q of ['', 'topic=jobs', 'feed=split', 'state=AL&city=Testville']) expect(stripIsNational(new URLSearchParams(q))).toBe(false)
  })

  async function withTown(url: string, items: ReelClip[], total: number) {
    saved.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: testville.id }
    vi.mocked(fetchReels).mockResolvedValueOnce({ items, total, kinds: [], limit: 12, offset: 0 })
    const client = new QueryClient()
    await client.prefetchQuery(followQuery({ target_type: 'place', target_id: testville.id }))
    client.setQueryData(stripQuery.queryKey, { items: [clip('n1', 'Farville')], total: 2325, kinds: [], limit: STRIP_ASKS, offset: 0 })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client}>
        <MemoryRouter initialEntries={[url]}>
          <ReelsStrip />
          <HomeTiles town={null} placeId={undefined} photo={null} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    saved.location = null
    return html
  }

  it('the strip and the tile show the town’s clips and the same count', async () => {
    const html = await withTown('/', [clip('a', 'Testville')], 106)
    expect(fetchReels).toHaveBeenCalledWith({ place: testville.id, limit: 12, offset: 0 })
    expect(html).toContain('Clips from Testville, AL')
    expect(html).toContain('See all 106 clips')
    expect(html).toContain('106 clips from Testville, AL')
    expect(html).toContain('href="/reels?reel=a"')
    expect(html).not.toContain('2,325')
  })

  it('on Home’s National tab they are everyone’s, read “Everywhere”, and their links name that list', async () => {
    const html = await withTown('/?scope=national', [clip('a', 'Testville')], 106)
    expect(html).toContain('Clips from public meetings · Everywhere')
    expect(html).not.toContain('National')
    expect(html).toContain('See all 2,325 clips')
    expect(html).toContain('2,325 clips from public meetings')
    expect(html).toContain('href="/reels?tab=national&amp;reel=n1"')
    expect(html.match(/href="\/reels\?tab=national"/g)).toHaveLength(2)
  })
})
