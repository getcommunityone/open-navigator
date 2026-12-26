import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import DataStories from './DataStories'

const catalog = vi.hoisted(() => ({ topics: undefined as unknown }))
vi.mock('../hooks/useTopicStories', () => ({
  useTopicStories: () => ({ topics: catalog.topics, stories: {}, live: [], pending: false, failed: false }),
}))
vi.mock('../components/stance/PlaceControl', () => ({ default: () => null }))

// Test stand-ins shaped like GET /api/topics rows, not warehouse figures.
const topic = (topic_id: number, query_id: string, name: string, meeting_count: number) => ({
  topic_id, name, query_id, keywords: [], transcript_occurrences: 0, source: 'curated', meeting_count,
})
const cards = () => {
  const html = renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={['/stories']}><DataStories /></MemoryRouter>
    </QueryClientProvider>,
  )
  expect(html).not.toMatch(/coming soon/i)
  return [...html.matchAll(/data-story-card="([^"]+)"/g)].map((m) => m[1])
}

describe('/stories lists only stories that open (#5375)', () => {
  beforeEach(() => { catalog.topics = undefined })

  it('leaves out topics with no meetings, and lists one once it has some', () => {
    catalog.topics = [topic(1, 'data-centers', 'Data centers', 9), topic(2, 'pickleball', 'Pickleball', 0)]
    expect(cards()).toEqual(['dc'])
    catalog.topics = [topic(1, 'data-centers', 'Data centers', 9), topic(2, 'pickleball', 'Pickleball', 5)]
    expect(cards()).toEqual(['dc', 'pickleball'])
  })

  it('lists data centers alone until the topics load', () => {
    expect(cards()).toEqual(['dc'])
  })
})
