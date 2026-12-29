// Places and topics here are test stand-ins.
import { describe, expect, it } from 'vitest'
import type { TopicSummary } from '../api/topics'
import type { FollowItem } from '../lib/follows'
import { feedScope, feedScopeLabel, feedSources, feedView, feedViewHref, mergeFeed } from './feed'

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
    expect(feedScopeLabel(scope(''))).toBe('Data centers, Testville')
  })

  it('is national when the reader follows nothing', () => {
    expect(scope('', [])).toEqual({ mode: 'all', place: null })
    expect(feedScopeLabel(scope('', []))).toBe('National')
  })

  it('is national on any pill but For you, and when the address says National', () => {
    for (const q of ['feed=latest', 'feed=contested', 'feed=flags', 'scope=national']) {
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

  it('merges the followed lists newest first, one card per meeting', () => {
    const a = [{ key: 'm1', date: '2026-01-02' }, { key: 'm2', date: null }]
    const b = [{ key: 'm3', date: '2026-02-01' }, { key: 'm1', date: '2026-01-02' }]
    expect(mergeFeed([a, b], 10).map((i) => i.key)).toEqual(['m3', 'm1', 'm2'])
    expect(mergeFeed([a, b], 1).map((i) => i.key)).toEqual(['m3'])
  })
})
