// @vitest-environment node
// "What people are talking about" (#5566). Every figure here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))

import type { LiveStory } from '../../utils/storyNav'
import { commentMetricsQuery } from './HomeQuotes'
import HomeTalking, { talkingLine, talkingTopics } from './HomeTalking'

const topics = [{ id: 'data-centers', title: 'Data centers' }, { id: 'housing', title: 'Housing' }] as unknown as LiveStory[]
function draw(node: React.ReactNode, metrics?: object) {
  const qc = new QueryClient()
  if (metrics) qc.setQueryData(commentMetricsQuery(null).queryKey, metrics)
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
    expect(draw(<HomeTalking inFeed />)).toMatch(/data-testid="talking-line"><\/span>/)
  })

  it('is the count of the page it opens, and of the data center topic page: one request, under one key', () => {
    const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')
    expect(read('./HomeTalking.tsx')).toContain('useQuery(commentMetricsQuery(asked, townId))')
    expect(read('../../pages/WhatPeopleSay.tsx')).toContain('commentMetricsQuery(s.state, townId)')
    expect(read('../stance/CommentMetricsBlock.tsx')).toContain("queryKey: ['dc-comment-metrics'")
    expect(commentMetricsQuery(null).queryKey).toEqual(['dc-comment-metrics', 2026, 'national', ''])
  })
})

describe('on a page about one state (#5596)', () => {
  it('gives that state’s count, names the state, and opens the page on it', () => {
    const qc = new QueryClient()
    qc.setQueryData(commentMetricsQuery(null).queryKey, { comments: 999, governments: 99 } as never)
    qc.setQueryData(commentMetricsQuery('AL').queryKey, { comments: 12, governments: 3 } as never)
    const html = (state: string | null) => renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><HomeTalking state={state} /></MemoryRouter></QueryClientProvider>)
    expect(html('AL')).toContain('12 speakers on data centers, at 3 local governments in Alabama, 2026')
    expect(html('AL')).toContain('href="/what-people-say?topic=data-centers&amp;state=AL"')
    expect(html(null)).toContain('999 speakers on data centers, at 99 local governments in 2026')
    expect(html(null)).toContain('href="/what-people-say"')
  })
})

describe('in the feed on a state’s address (#5633)', () => {
  const inFeed = (al: object) => {
    const qc = new QueryClient()
    qc.setQueryData(commentMetricsQuery(null).queryKey, { comments: 999, governments: 99 } as never)
    qc.setQueryData(commentMetricsQuery('AL').queryKey, al as never)
    return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><HomeTalking inFeed state="AL" /></MemoryRouter></QueryClientProvider>)
  }
  it('gives the count of that state', () => {
    const html = inFeed({ comments: 12, governments: 3 })
    expect(html).toContain('in Alabama, 2026')
    expect(html).toMatch(/<h3[^>]*>What people are talking about<\/h3>/)
  })
  it('gives the whole country’s, and opens it, when the state has no speaker on record', () => {
    const html = inFeed({ comments: 0, governments: 0 })
    expect(html).toContain('999 speakers on data centers, at 99 local governments in 2026')
    expect(html).toContain('href="/what-people-say"')
    expect(html).not.toContain('Alabama')
  })
})

describe('in the feed of a reader with a town (#5831)', () => {
  const ID = 'testville_0100001'
  const town = { jurisdiction_id: ID, name: 'Testville', state_code: 'AL', state: 'Alabama', governments: [] }
  /** The state and the country both have speakers: neither may ever stand in for the town. */
  const inFeed = (own?: object) => {
    const qc = new QueryClient()
    qc.setQueryData(commentMetricsQuery(null).queryKey, { comments: 999, governments: 99 } as never)
    qc.setQueryData(commentMetricsQuery('AL').queryKey, { comments: 51, governments: 3 } as never)
    if (own) qc.setQueryData(commentMetricsQuery(null, ID).queryKey, own as never)
    return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><HomeTalking inFeed townId={ID} /></MemoryRouter></QueryClientProvider>)
  }
  it('gives the count of the town’s own governments, names the town, and opens the page on it', () => {
    const html = inFeed({ comments: 10, governments: 1, town })
    expect(html).toContain('10 speakers on data centers, at 1 local government serving Testville, Alabama, in 2026')
    expect(html).toContain('href="/what-people-say?topic=data-centers&amp;state=AL&amp;city=Testville&amp;town=testville_0100001"')
  })
  it('is not there with no speaker on record: never the state’s count, nor the country’s', () => {
    expect(inFeed({ comments: 0, governments: 0, town })).toBe('')
  })
  it('is not there while the count is read, so no other place’s number flashes', () => {
    expect(inFeed()).toBe('')
  })
})

describe('the banner', () => {
  it('opens our own page of that name, from the short Home and from the feed', () => {
    for (const html of [draw(<HomeTalking />), draw(<HomeTalking topics={topics} />, { comments: 5, governments: 2 })]) expect(html).toContain('href="/what-people-say"')
  })

  it('lists only the six topics of the short list, in its order, and only the live ones', () => {
    const live = ['housing', 'short-term-rentals', 'data-centers', 'guns', 'schools'].map((id) => ({ id, title: id })) as unknown as LiveStory[]
    expect(talkingTopics(live).map((t) => t.id)).toEqual(['data-centers', 'short-term-rentals', 'guns'])
    expect(talkingTopics([])).toEqual([])
  })

  it('gives no count beside a topic: none is held here that is sure to equal its page’s', () => {
    const list = /<ul[^>]*data-testid="home-talking-topics"[\s\S]*?<\/ul>/.exec(draw(<HomeTalking topics={topics} />, { comments: 5, governments: 2 }))![0]
    expect(list.split(/<[^>]*>/).join('')).not.toMatch(/\d/)
  })

  it('asks a question on each topic’s card, beside its picture, with the pictures credited', () => {
    const live = ['data-centers', 'license-plate-readers', 'short-term-rentals', 'guns', 'pickleball', 'water-fluoridation'].map((id) => ({ id, title: id })) as unknown as LiveStory[]
    const html = draw(<HomeTalking topics={live} />)
    expect(html.match(/<li/g)).toHaveLength(6)
    // Three real meetings, and an illustration for each topic with no still chosen.
    expect(html.match(/data-topic-still=/g)).toHaveLength(3)
    expect(html.match(/data-story-picture=/g)).toHaveLength(3)
    expect(html.match(/font-display text-\[17px\][^>]*>[^<]+\?</g)).toHaveLength(6)
    expect(html).toContain('data-testid="picture-note"')
  })

  it('credits the meetings, and says nothing of AI when every picture is a real one', () => {
    const live = ['data-centers', 'license-plate-readers', 'short-term-rentals'].map((id) => ({ id, title: id })) as unknown as LiveStory[]
    const html = draw(<HomeTalking topics={live} />)
    expect(html).toContain('Pictures: public meetings in Barron County, Wisconsin; Tuscaloosa, Alabama; Orem, Utah')
    expect(html).not.toContain('AI illustration')
  })

  it('holds the topics’ room while the list is read, and never shows part of it', () => {
    const html = draw(<HomeTalking topics={topics.slice(0, 1)} waiting />)
    expect(html).toContain('data-testid="home-talking-waiting"')
    expect(html).not.toContain('data-testid="home-talking-topics"')
    expect(draw(<HomeTalking topics={topics} />)).not.toContain('home-talking-waiting')
    expect(draw(<HomeTalking waiting />)).not.toContain('home-talking-waiting')
  })

  it('lists our topics on Home’s short page, and is one row inside the feed', () => {
    const html = draw(<HomeTalking topics={topics} />)
    expect(html).toContain('href="/stories/data-centers"')
    expect(html).toContain('href="/stories/housing"')
    expect(html).toMatch(/<h2[^>]*>What people are talking about<\/h2>/)
    const row = draw(<HomeTalking inFeed />)
    expect(row).not.toContain('data-testid="home-talking-topics"')
    expect(row).toMatch(/<h3[^>]*>What people are talking about<\/h3>/)
  })
})
