import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { NewsItem } from '../../api/news'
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
  story_at: '2026-12-14T12:00:00Z',
  story_at_precision: 'exact',
  state_code: 'GA',
  archive_url: 'https://web.archive.org/web/20261215/https://roughdraftatlanta.com/',
}

describe('PlaceNewsList', () => {
  it('renders publisher monogram badge, linked headline, date, author, and archive link', () => {
    const html = renderToStaticMarkup(<PlaceNewsList items={[base]} />)
    expect(html).toContain('data-testid="news-publisher-badge">RD</span>')
    expect(html).toContain('Rough Draft Atlanta')
    expect(html).toContain(`href="${base.url}"`)
    expect(html).toContain('Dec 14, 2026 · By Jane Reporter')
    expect(html).toContain(`href="${base.archive_url}"`)
    expect(html).toContain('Saved copy at the Internet Archive')
  })

  it('falls back to hostname monogram and omits author when absent', () => {
    const item: NewsItem = {
      ...base,
      news_story_id: 's2',
      publisher: null,
      author: null,
      url: 'https://www.seattletimes.com/seattle-news/transit',
      archive_url: null,
    }
    const html = renderToStaticMarkup(<PlaceNewsList items={[item]} />)
    expect(html).toContain('data-testid="news-publisher-badge">SE</span>')
    expect(html).toContain('seattletimes.com')
    expect(html).toContain('Dec 14, 2026')
    expect(html).not.toContain('By ')
    expect(html).not.toContain('data-testid="news-archive-link"')
  })

  it('keeps search-only pasted stories as plain text with a search link', () => {
    const item: NewsItem = {
      ...base,
      news_story_id: 's3',
      url_kind: 'search',
      url: 'https://news.google.com/search?q=test',
    }
    const html = renderToStaticMarkup(<PlaceNewsList items={[item]} />)
    expect(html).toContain(base.title)
    expect(html).toContain('Search for this story')
    expect(html).toContain(`href="${item.url}"`)
    expect(html).not.toContain(`>${base.title}</a>`)
  })
})
