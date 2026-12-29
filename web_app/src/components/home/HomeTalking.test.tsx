// @vitest-environment node
// "What people are talking about" (#5566). Every figure here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

import type { LiveStory } from '../../utils/storyNav'
import HomeTalking, { TALKING_HREF, TALKING_HREF_SHORT, talkingLine, talkingQuery, talkingTopics } from './HomeTalking'

const topics = [{ id: 'data-centers', title: 'Data centers' }, { id: 'housing', title: 'Housing' }] as unknown as LiveStory[]
function draw(node: React.ReactNode, metrics?: object) {
  const qc = new QueryClient()
  if (metrics) qc.setQueryData(talkingQuery.queryKey, metrics)
  return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
}

describe('the line under the heading', () => {
  it('is one count we hold, with its topic, its places and its year', () => {
    expect(talkingLine({ comments: 1234, governments: 56 })).toBe('1,234 speakers on data centers, at 56 local governments in 2026')
    expect(talkingLine({ comments: 1, governments: 1 })).toBe('1 speaker on data centers, at 1 local government in 2026')
  })

  it('has no number when we hold none, and nothing while it loads', () => {
    expect(talkingLine(undefined)).toBe('Public speakers, in their own words')
    expect(talkingLine({ comments: 0, governments: 0 })).not.toMatch(/\d/)
    expect(draw(<HomeTalking />)).toMatch(/data-testid="talking-line"><\/span>/)
  })

  it('is the topic page’s own count: the same request, under the same key', () => {
    const block = readFileSync(new URL('../stance/CommentMetricsBlock.tsx', import.meta.url), 'utf8')
    expect(block).toContain("queryKey: ['dc-comment-metrics'")
    expect(talkingQuery.queryKey).toEqual(['dc-comment-metrics', 2026, 'national', ''])
  })
})

describe('the banner', () => {
  it('opens our own page for it, or the quotes under the feed; the short Home has none, so it never points at its own page', () => {
    expect(['/what-people-say', '#quotes']).toContain(TALKING_HREF)
    expect(['/what-people-say', '/?scope=national#quotes']).toContain(TALKING_HREF_SHORT)
    expect(draw(<HomeTalking />, { comments: 5, governments: 2 })).toContain(`href="${TALKING_HREF}"`)
    expect(draw(<HomeTalking topics={topics} />, { comments: 5, governments: 2 })).toContain(`href="${TALKING_HREF_SHORT}"`)
  })

  it('lists only the six topics of the short list, in its order, and only the live ones', () => {
    const live = ['housing', 'short-term-rentals', 'data-centers', 'guns', 'schools'].map((id) => ({ id, title: id })) as unknown as LiveStory[]
    expect(talkingTopics(live).map((t) => t.id)).toEqual(['data-centers', 'short-term-rentals', 'guns'])
    expect(talkingTopics([])).toEqual([])
  })

  it('gives no count beside a topic: none is held here that is sure to equal its page’s', () => {
    const list = /<ul[^>]*data-testid="home-talking-topics"[\s\S]*?<\/ul>/.exec(draw(<HomeTalking topics={topics} />, { comments: 5, governments: 2 }))![0]
    expect(list.replace(/<[^>]+>/g, '')).not.toMatch(/\d/)
  })

  it('lists our topics on Home’s short page, and is one row inside the feed', () => {
    const html = draw(<HomeTalking topics={topics} />)
    expect(html).toContain('href="/stories/data-centers"')
    expect(html).toContain('href="/stories/housing"')
    expect(html).toMatch(/<h2[^>]*>What people are talking about<\/h2>/)
    const row = draw(<HomeTalking />)
    expect(row).not.toContain('data-testid="home-talking-topics"')
    expect(row).toMatch(/<h3[^>]*>What people are talking about<\/h3>/)
  })
})
