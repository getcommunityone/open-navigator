// Places and topics here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { TopicSummary } from '../api/topics'
import type { FollowItem } from '../lib/follows'
import { feedHref, feedScope, feedScopeLabel, feedSources, feedTab, feedTopic, feedView, feedWhat, homeShape, homeState, mergeFeed, nationalInstead, showsBlock, withoutBlock, shownView, talkingAbout, TOWNS_HREF, townParts, type FeedSource } from './feed'

const follow = (target_type: FollowItem['target_type'], target_id: string, label: string | null = null): FollowItem => ({
  target_type,
  target_id,
  label,
  url: null,
  created_at: null,
  notify: false,
})
const topic = (topic_id: number, query_id: string, status?: TopicSummary['status']): TopicSummary => ({
  topic_id,
  query_id,
  name: query_id,
  keywords: [],
  transcript_occurrences: 0,
  status,
})
const sources = feedSources(
  [follow('topic', 'data-centers'), follow('place', 't_1', 'Testville'), follow('leader', 'p_1'), follow('topic', 'retired')],
  [topic(7, 'data-centers'), topic(8, 'retired', 'retired')],
  new Map([['data-centers', 'Data centers']]),
)
const scope = (query: string, from = sources) => feedScope(new URLSearchParams(query), from)

describe('the home feed filter', () => {
  it('lists followed topics and places, not leaders or retired topics', () => {
    expect(sources).toEqual([
      { kind: 'topic', slug: 'data-centers', topicId: 7, name: 'Data centers' },
      { kind: 'place', jurisdictionId: 't_1', name: 'Testville', followed: true },
    ])
  })

  it('filters to what the reader follows, and the label names it', () => {
    expect(scope('')).toEqual({ mode: 'following', sources })
    // The towns are the scope: a followed topic is held to them.
    expect(feedScopeLabel(scope(''))).toBe('Testville')
  })

  it('is national when the reader follows nothing', () => {
    expect(scope('', [])).toEqual({ mode: 'all', place: null })
    expect(feedScopeLabel(scope('', []))).toBe('National')
  })

  it('is national on any of National’s filters, and when the address says National', () => {
    for (const q of ['feed=decided', 'feed=latest', 'feed=flags', 'feed=followed', 'scope=national', 'scope=national&feed=split']) {
      expect(scope(q)).toEqual({ mode: 'all', place: null })
    }
    expect(feedView(new URLSearchParams('feed=nonsense'))).toBe('foryou')
  })

  it('keeps the place, National or the town when a button is pressed, and a topic and a list clear each other', () => {
    const href = (query: string, to: Parameters<typeof feedHref>[1]) => feedHref(new URLSearchParams(query), to)
    expect(href('state=AL&city=Exampleton&feed=latest&q=x', { view: 'split' })).toBe('/?state=AL&city=Exampleton&feed=split')
    expect(href('scope=national&feed=latest', { topic: 'public-safety' })).toBe('/?scope=national&topic=public-safety')
    expect(href('scope=national&topic=public-safety', { view: 'decided' })).toBe('/?scope=national')
    expect(href('town=t_1', { topic: 'public-safety' })).toBe('/?town=t_1&topic=public-safety')
    expect(href('town=t_1&topic=public-safety', { town: 't_2' })).toBe('/?town=t_2')
    // Never the plain address, which can open on My block (#6054).
    expect(href('town=t_1', { town: null })).toBe(TOWNS_HREF)
    expect(href('', { view: 'foryou' })).toBe(TOWNS_HREF)
    expect(href('scope=towns', { topic: 'housing' })).toBe('/?scope=towns&topic=housing')
    // An old National address with no "scope" stays National.
    expect(href('feed=latest', { topic: 'public-safety' })).toBe('/?scope=national&topic=public-safety')
  })

  it('is one of the reader’s towns when the address names it, with the heading saying which', () => {
    const two = [...sources, { kind: 'place', jurisdictionId: 't_2', name: 'Otherton, AL', followed: true }] as FeedSource[]
    expect(feedScopeLabel(scope('', two))).toBe('Testville · Otherton, AL')
    expect(feedScopeLabel(scope('town=t_2', two))).toBe('Otherton, AL')
    expect(scope('town=t_2', two)).toMatchObject({ mode: 'following', sources: [{ jurisdictionId: 't_2' }, { slug: 'data-centers' }] })
    // Someone else's town isn't one of theirs, so nothing is narrowed.
    expect(feedScopeLabel(scope('town=t_9', two))).toBe('Testville · Otherton, AL')
  })

  it('says National beside the topics of a reader with no town, and has no town to hold a topic button to', () => {
    const topicOnly = sources.filter((s) => s.kind === 'topic')
    expect(feedScopeLabel(scope('', topicOnly))).toBe('Data centers · National')
    expect(scope('topic=public-safety', topicOnly)).toEqual({ mode: 'all', place: null })
  })

  it('names what the list holds, and never calls a topic rising or hottest', () => {
    expect(feedWhat('decided', null)).toBe('Recent decisions')
    expect(feedWhat('decided', 'Housing and zoning')).toBe('The latest on housing and zoning')
    expect(feedWhat('split', null)).toBe('Split votes')
    for (const v of ['decided', 'split', 'latest', 'flags', 'followed'] as const) expect(feedWhat(v, null)).not.toMatch(/\b(?:hot|hottest|rising|trending|top)\b/i)
    expect(feedTopic(new URLSearchParams('topic=Housing-And-Zoning'))).toBe('housing-and-zoning')
    expect(feedTopic(new URLSearchParams('topic=%3Cb%3E'))).toBeNull()
  })

  it('reads a town’s city and state from its name, and none from a name with no state', () => {
    expect(townParts('Otherton, AL')).toEqual({ city: 'Otherton', stateCode: 'AL' })
    expect(townParts('Testville City Schools')).toBeNull()
  })

  it('takes a place in the address over the follows', () => {
    expect(scope('state=al&city=Exampleton')).toEqual({ mode: 'all', place: { stateCode: 'AL', city: 'Exampleton' } })
    expect(feedScopeLabel(scope('state=al&city=Exampleton'))).toBe('Exampleton, AL')
  })

  it('lists the reader’s own towns first, each once, under the names the site gives them (#5524)', () => {
    const own = [{ id: 't_1', label: 'Testville, AL' }]
    const names = new Map([['data-centers', 'Data centers'], ['t_2', 'Otherton, AL']])
    const all = feedSources([follow('topic', 'data-centers'), follow('place', 't_1', 'Testville'), follow('place', 't_2', 'Otherton')], [topic(7, 'data-centers')], names, own)
    expect(all.map((s) => s.name)).toEqual(['Testville, AL', 'Data centers', 'Otherton, AL'])
    // A town alone, with nothing followed, is enough for the reader's own tab.
    expect(feedScope(new URLSearchParams(), feedSources([], [], names, own))).toEqual({ mode: 'following', sources: [{ kind: 'place', jurisdictionId: 't_1', name: 'Testville, AL', followed: false }] })
  })

  it('says which tab the feed is on: a place in the address is on neither', () => {
    expect(feedTab(scope(''))).toBe('mine')
    expect(feedTab(scope('', []))).toBe('national')
    expect(feedTab(scope('feed=decided'))).toBe('national')
    expect(feedTab(scope('state=AL&city=Exampleton'))).toBeNull()
  })

  it('always marks one filter: the page’s own address is the decisions', () => {
    const shown = (query: string) => shownView(feedView(new URLSearchParams(query)))
    for (const q of ['', 'scope=national', 'state=AL', 'feed=decided']) expect(shown(q), q).toBe('decided')
    expect(shown('feed=flags')).toBe('flags')
    // "Disputed decisions" was the old name; its links open the split votes.
    expect(shown('state=AL&feed=contested')).toBe('split')
  })

  it('says why a reader with a town sees the whole country, and nothing when they asked for it (#5532)', () => {
    const town = { name: 'Nowhere', stateCode: 'AL' }
    const why = (query: string, from = [] as typeof sources, failed = false, t: typeof town | null = town) => nationalInstead(new URLSearchParams(query), scope(query, from), t, failed)
    expect(why('')).toBe('We have no recorded meetings for Nowhere, AL yet. These are from the whole country.')
    expect(why('', [], true)).toBe('Meetings for Nowhere, AL could not be loaded right now. These are from the whole country.')
    for (const query of ['feed=decided', 'scope=national', 'state=GA']) expect(why(query, [], true), query).toBeNull()
    expect(why('', sources)).toBeNull()
    expect(why('', [], false, null)).toBeNull()
  })

  it('merges the followed lists newest first, one card per meeting', () => {
    const a = [{ key: 'm1', date: '2026-01-02' }, { key: 'm2', date: null }]
    const b = [{ key: 'm3', date: '2026-02-01' }, { key: 'm1', date: '2026-01-02' }]
    expect(mergeFeed([a, b], 10).map((i) => i.key)).toEqual(['m3', 'm1', 'm2'])
    expect(mergeFeed([a, b], 1).map((i) => i.key)).toEqual(['m3'])
  })
})

describe('which Home the reader gets (#5566)', () => {
  const nobody = { town: false, sources: 0, pending: false }
  const shape = (query: string, reader = nobody) => homeShape(new URLSearchParams(query), reader)

  it('is the short one when no town is known and nothing is asked for', () => {
    expect(shape('')).toBe('short')
    expect(shape('utm_source=x')).toBe('short')
  })

  it('is the feed for a known town, and for National, a place or a filter in the address', () => {
    expect(shape('', { ...nobody, town: true })).toBe('feed')
    expect(shape('', { ...nobody, sources: 1 })).toBe('feed')
    for (const q of ['scope=national', 'state=AL', 'state=AL&city=Exampleton', 'feed=latest', 'topic=public-safety']) expect(shape(q), q).toBe('feed')
  })

  it('waits for a signed-in reader whose towns are still being read, so neither is drawn and then swapped', () => {
    expect(shape('', { ...nobody, pending: true })).toBe('wait')
    expect(shape('scope=national', { ...nobody, pending: true })).toBe('feed')
  })
})

describe('whose speakers “What people are talking about” counts (#5831)', () => {
  const ID = 'testville_0100001'
  const at = (q: string, townId: string | undefined = ID, hasTown = true) => talkingAbout(new URLSearchParams(q), townId, hasTown)
  it('is the town’s own governments, for a reader with a town and on a town’s address, whatever the filter', () => {
    for (const q of ['', 'feed=split', 'feed=latest', 'topic=housing', 'state=GA&city=Testville']) expect(at(q), q).toEqual({ state: null, townId: ID })
  })
  it('is nobody’s, never the state’s or the country’s, while the town’s record isn’t known or isn’t held', () => {
    expect(talkingAbout(new URLSearchParams(''), undefined, true)).toBeNull()
    expect(talkingAbout(new URLSearchParams('state=GA&city=Testville'), undefined, true)).toBeNull()
  })
  it('is unchanged on a state’s address, on National, and for a reader with no town', () => {
    expect(at('state=GA')).toEqual({ state: 'GA', townId: null })
    expect(at('scope=national')).toEqual({ state: null, townId: null })
    expect(talkingAbout(new URLSearchParams(''), undefined, false)).toEqual({ state: null, townId: null })
  })
})

describe('the state Home’s quotes are held to (#5633)', () => {
  const at = (q: string, town: string | null = 'AL') => homeState(new URLSearchParams(q), town)
  it('is the reader’s own, or the one in the address', () => {
    expect(at('')).toBe('AL')
    expect(at('feed=split')).toBe('AL')
    expect(at('state=GA')).toBe('GA')
    expect(at('state=GA&city=Testville')).toBe('GA')
  })
  it('is none on National, and none with no town', () => {
    expect(at('scope=national')).toBeNull()
    expect(at('scope=national&state=GA')).toBeNull()
    expect(at('', null)).toBeNull()
  })
})

describe('the list Home opens on (#6054)', () => {
  const at = (q: string, o: Partial<Parameters<typeof showsBlock>[1]> = {}) =>
    showsBlock(new URLSearchParams(q), { signedIn: true, townPicked: false, area: { isError: false, data: { following: true } }, ...o })
  it('is My block for a signed-in reader with a neighborhood saved, and while it is read', () => {
    expect(at('')).toBe(true)
    expect(at('', { area: { isError: false } })).toBe(true)
  })
  it('is their towns signed out, with none saved, when it can’t be read, or when they just picked a town', () => {
    expect(at('', { signedIn: false })).toBe(false)
    expect(at('', { area: { isError: false, data: { following: false } } })).toBe(false)
    expect(at('', { area: { isError: true } })).toBe(false)
    expect(at('', { townPicked: true })).toBe(false)
  })
  it('is what the address asks for, when it asks', () => {
    for (const q of [TOWNS_HREF.slice(2), 'scope=national', 'state=GA', 'topic=housing', 'feed=split', 'town=t_1']) expect(at(q), q).toBe(false)
    expect(at('scope=block')).toBe(true)
  })
  it('is never My block signed out: its address reads as Home’s plain one, and every other address stays as it is (#6101)', () => {
    const out = withoutBlock(new URLSearchParams('scope=block'))
    expect(out.toString()).toBe('')
    expect(showsBlock(out, { signedIn: false, townPicked: false, area: { isError: false } })).toBe(false)
    for (const q of ['', 'scope=towns', 'scope=national', 'state=GA&city=Testville', 'topic=housing']) expect(withoutBlock(new URLSearchParams(q)).toString()).toBe(q)
  })
  it('reads the towns’ own address as the reader’s towns', () => {
    const mine: FeedSource[] = [{ kind: 'place', jurisdictionId: 'testville_1', name: 'Testville, AL', followed: false }]
    expect(feedTab(feedScope(new URLSearchParams(TOWNS_HREF.slice(2)), mine))).toBe('mine')
  })
})
