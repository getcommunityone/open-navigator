import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { NewsItem } from '../../api/news'
import { newsDate } from '../stance/NewsBlock'
import PlaceNewsList from './PlaceNewsList'

const base: NewsItem = {
  news_story_id: 's1',
  news_item_id: 'i1',
  title: 'Dunwoody City Council passes 2027 budget',
  title_marked: 'Dunwoody <mark>City Council</mark> passes 2027 budget',
  url: 'https://roughdraftatlanta.com/2026/12/14/dunwoody-budget',
  url_kind: 'article',
  publisher: 'Rough Draft Atlanta',
  author: 'Jane Reporter',
  story_at: '2026-12-10T12:00:00Z',
  story_at_precision: 'exact',
  state_code: 'GA',
  archive_url: 'https://web.archive.org/web/20261215/https://roughdraftatlanta.com/',
}

const render = (node: ReactElement) => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)

describe('PlaceNewsList', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-20T18:00:00Z'))
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('uses monogram badge for roughdraftatlanta.com whose favicon is blank', () => {
    const html = render(<PlaceNewsList items={[base]} />)
    expect(html).toContain('data-testid="news-publisher-badge">RD</span>')
    expect(html).not.toContain('data-testid="news-publisher-favicon"')
    expect(html).toContain('Rough Draft Atlanta')
    expect(html).toMatch(new RegExp(`href="/news/s1"[^>]*>${base.title}</a>`))
    expect(html).not.toContain(`href="${base.url}"`)
    expect(html).toContain('Dec 10, 2026 · By Jane Reporter')
    expect(html).toContain(`href="${base.archive_url}"`)
    expect(html).toContain('aria-label="Archived homepage snapshot at the Internet Archive"')
    expect(html).toContain('title="Internet Archive snapshot of the homepage where this headline appeared"')
    expect(html).toContain('>Archived</a>')
  })

  it('marks a story about the county with its name, and no other story (#5937)', () => {
    expect(render(<PlaceNewsList items={[{ ...base, county_name: 'DeKalb County' }]} />)).toContain('data-testid="news-county">DeKalb County</span>')
    expect(render(<PlaceNewsList items={[base]} />)).not.toContain('news-county')
  })

  it('renders direct publisher favicon for outlets with valid icons', () => {
    const html = render(<PlaceNewsList items={[{ ...base, url: 'https://ajc.com/2026/12/14/story', publisher: 'Atlanta Journal-Constitution' }]} />)
    expect(html).toContain('data-testid="news-publisher-favicon"')
    expect(html).toContain('src="https://ajc.com/favicon.ico"')
    expect(html).toContain('referrerPolicy="no-referrer"')
    expect(html).toContain('loading="lazy"')
  })

  it('shows relative times for stories from the last 7 days', () => {
    const recent: NewsItem = {
      ...base,
      news_story_id: 's-recent',
      story_at: '2026-12-18T12:00:00Z',
      story_at_precision: 'about',
    }
    const html = render(<PlaceNewsList items={[recent]} />)
    expect(html).toContain('about 2 days ago · By Jane Reporter')
  })

  it('strips www. for favicon host and omits author when absent', () => {
    const item: NewsItem = {
      ...base,
      news_story_id: 's2',
      publisher: null,
      author: null,
      url: 'https://www.seattletimes.com/seattle-news/transit',
      archive_url: null,
    }
    const html = render(<PlaceNewsList items={[item]} />)
    expect(html).toContain('src="https://seattletimes.com/favicon.ico"')
    expect(html).toContain('seattletimes.com')
    expect(html).toContain('Dec 10, 2026')
    expect(html).not.toContain('By ')
    expect(html).not.toContain('data-testid="news-archive-link"')
  })

  it('opens our story page for a search-only pasted story, with the search as its own labelled link (#5294)', () => {
    const item: NewsItem = {
      ...base,
      news_story_id: 's3',
      url_kind: 'search',
      url: 'https://news.google.com/search?q=test',
    }
    const html = render(<PlaceNewsList items={[item]} />)
    expect(html).toContain('data-testid="news-publisher-badge">RD</span>')
    expect(html).not.toContain('data-testid="news-publisher-favicon"')
    expect(html).toContain(base.title)
    expect(html).toContain('Search for this story')
    expect(html).toContain(`href="${item.url}"`)
    expect(html).toMatch(new RegExp(`href="/news/s3"[^>]*>${base.title}</a>`))
    // Same tab: only the search link opens a new one (the fixture's archive link is the other).
    expect(html).not.toMatch(/<a [^>]*href="\/news\/s3"[^>]*target=/)
  })
})

describe('newsDate', () => {
  const now = new Date('2026-12-20T18:00:00Z')

  it('formats timestamps within the last week relatively', () => {
    expect(newsDate('2026-12-20T17:59:45Z', 'exact', now)).toBe('just now')
    expect(newsDate('2026-12-20T17:55:00Z', 'exact', now)).toBe('5 minutes ago')
    expect(newsDate('2026-12-20T17:00:00Z', 'exact', now)).toBe('1 hour ago')
    expect(newsDate('2026-12-20T13:00:00Z', 'exact', now)).toBe('5 hours ago')
    expect(newsDate('2026-12-19T17:00:00Z', 'exact', now)).toBe('1 day ago')
    expect(newsDate('2026-12-18T12:00:00Z', 'about', now)).toBe('about 2 days ago')
  })

  it('formats timestamps 7+ days old as absolute UTC dates', () => {
    expect(newsDate('2026-12-13T18:00:00Z', 'exact', now)).toBe('Dec 13, 2026')
    expect(newsDate('2026-11-22T12:00:00Z', 'about', now)).toBe('about Nov 22, 2026')
  })
})
