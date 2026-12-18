import { QueryClient } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const dcMentions = vi.fn((..._args: unknown[]) => Promise.resolve({ items: [] }))
const dcPositions = vi.fn((..._args: unknown[]) => Promise.resolve({ quotes: {} }))
const topicStates = vi.fn((..._args: unknown[]) => Promise.resolve({ states: [], newest: [] }))
const topicPlaces = vi.fn((..._args: unknown[]) => Promise.resolve({ by_place: [] }))
const topicCaptionFacts = vi.fn((..._args: unknown[]) => Promise.resolve({}))
const topicStanceMap = vi.fn((..._args: unknown[]) => Promise.resolve({ by_state: [] }))
const fetchTopo = vi.fn((..._args: unknown[]) => Promise.resolve({ type: 'Topology' }))

vi.mock('../api/dataCenters', () => ({
  fetchDataCenterMeetingMentions: (...args: unknown[]) => dcMentions(...args),
  fetchDataCenterPositions: (...args: unknown[]) => dcPositions(...args),
}))
vi.mock('../api/topics', () => ({
  fetchTopicCaptionFacts: (...args: unknown[]) => topicCaptionFacts(...args),
  fetchTopicPlaces: (...args: unknown[]) => topicPlaces(...args),
  fetchTopicStanceMap: (...args: unknown[]) => topicStanceMap(...args),
  fetchTopicStates: (...args: unknown[]) => topicStates(...args),
}))
vi.mock('../lib/dotMatrix', () => ({
  COUNTIES_ALBERS_TOPO: 'counties.json',
  STATES_ALBERS_TOPO: 'states.json',
  fetchTopo: (...args: unknown[]) => fetchTopo(...args),
}))

import { prefetchHeroTopic } from './heroPrefetch'

describe('prefetchHeroTopic (#3479)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('skips national per-state quotes when a state is selected for a topic story and drops state-map', async () => {
    const qc = new QueryClient()
    await prefetchHeroTopic(qc, { id: 'water-fluoridation', topicId: 100003, story: true }, 'TX', null)

    expect(topicStates).toHaveBeenCalledTimes(1)
    expect(topicStates).toHaveBeenCalledWith(100003, { quotes_per_state: 0 })
    expect(topicPlaces).toHaveBeenCalledWith(100003, 'TX')
    expect(topicCaptionFacts).toHaveBeenCalledWith('water-fluoridation', 'TX', null)
    expect(topicStanceMap).not.toHaveBeenCalled()
  })

  it('prefetches per-state quotes nationally for a topic story, still without state-map', async () => {
    const qc = new QueryClient()
    await prefetchHeroTopic(qc, { id: 'water-fluoridation', topicId: 100003, story: true }, null, null)

    expect(topicStates).toHaveBeenCalledWith(100003, { quotes_per_state: 0 })
    expect(topicStates).toHaveBeenCalledWith(100003, { quotes_per_state: 3 })
    expect(topicPlaces).not.toHaveBeenCalled()
    expect(topicStanceMap).not.toHaveBeenCalled()
  })

  it('skips national data-centers quotes when a state is selected', async () => {
    const qc = new QueryClient()
    await prefetchHeroTopic(qc, { id: 'data-centers', topicId: 40, story: true }, 'AL', null)

    expect(dcPositions).not.toHaveBeenCalled()
    expect(dcMentions).toHaveBeenCalledTimes(1)
    expect(dcMentions).toHaveBeenCalledWith({ state: 'AL', limit: 200 })
    expect(topicCaptionFacts).toHaveBeenCalledWith('data-centers', 'AL', null)
  })

  it('prefetches national data-centers quotes when no state is selected', async () => {
    const qc = new QueryClient()
    await prefetchHeroTopic(qc, { id: 'data-centers', topicId: 40, story: true }, null, null)

    expect(dcMentions).toHaveBeenCalledWith({ quotesPerState: 3 })
    expect(dcPositions).toHaveBeenCalledWith({ limit: 10, perState: 3 })
  })
})
