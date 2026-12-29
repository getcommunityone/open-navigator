// Places and topics here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { TopicSummary } from '../api/topics'
import type { FollowItem } from '../lib/follows'
import { feedScope, feedScopeLabel, feedSources, feedTab, feedView, feedViewHref, mergeFeed, nationalInstead, shownView } from './feed'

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
      { kind: 'place', jurisdictionId: 't_1', name: 'Testville' },
    ])
  })

  it('filters to what the reader follows, and the label names it', () => {
    expect(scope('')).toEqual({ mode: 'following', sources })
    expect(feedScopeLabel(scope(''))).toBe('Data centers · Testville')
  })

  it('is national when the reader follows nothing', () => {
    expect(scope('', [])).toEqual({ mode: 'all', place: null })
    expect(feedScopeLabel(scope('', []))).toBe('National')
  })

  it('is national on any of National’s filters, and when the address says National', () => {
    for (const q of ['feed=decided', 'feed=latest', 'feed=contested', 'feed=flags', 'scope=national']) {
      expect(scope(q)).toEqual({ mode: 'all', place: null })
    }
    expect(feedView(new URLSearchParams('feed=nonsense'))).toBe('foryou')
  })

  it('keeps the place when a pill is picked', () => {
    const params = new URLSearchParams('state=AL&city=Exampleton&feed=latest&q=x')
    expect(feedViewHref(params, 'contested')).toBe('/?state=AL&city=Exampleton&feed=contested')
    expect(feedViewHref(new URLSearchParams(), 'foryou')).toBe('/')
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
    expect(feedScope(new URLSearchParams(), feedSources([], [], names, own))).toEqual({ mode: 'following', sources: [{ kind: 'place', jurisdictionId: 't_1', name: 'Testville, AL' }] })
  })

  it('says which tab the feed is on: a place in the address is on neither', () => {
    expect(feedTab(scope(''))).toBe('mine')
    expect(feedTab(scope('', []))).toBe('national')
    expect(feedTab(scope('feed=decided'))).toBe('national')
    expect(feedTab(scope('state=AL&city=Exampleton'))).toBeNull()
  })

  it('always marks one filter: the page’s own address is one of them too', () => {
    const shown = (query: string, from = sources) => shownView(feedView(new URLSearchParams(query)), scope(query, from))
    expect(shown('')).toBe('foryou')
    expect(shown('', [])).toBe('decided')
    expect(shown('scope=national')).toBe('decided')
    expect(shown('feed=flags')).toBe('flags')
    // A place has no "with decisions" list, so its newest meetings are shown and marked.
    expect(shown('state=AL')).toBe('latest')
    expect(shown('state=AL&feed=decided')).toBe('latest')
    expect(shown('state=AL&feed=contested')).toBe('contested')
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
