import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { NewsItem } from '../../api/news'
import { NEWS_MAX, NewsBlockView } from './NewsBlock'

// Test-only headlines: nothing here is served by the app.
const item = (i: number, over: Partial<NewsItem> = {}): NewsItem => ({
  news_item_id: `n${i}`,
  title: `Test council delays data center vote ${i}`,
  title_marked: `Test council delays <mark>data center</mark> vote ${i}`,
  url: `https://news.example/${i}`,
  publisher: 'Test Times',
  story_at: '2026-12-01T12:00:00Z',
  state_code: 'AL',
  ...over,
})

describe('NewsBlock (#1834)', () => {
  it('lists outlet, date and the headline as an external link with the match marked', () => {
    const html = renderToStaticMarkup(<NewsBlockView scopeLabel="Alabama" status="ready" items={[item(1)]} />)
    expect(html).toContain('In the news · Alabama')
    expect(html).toContain('Test Times · Dec 1, 2026')
    expect(html).toContain('href="https://news.example/1"')
    expect(html).toContain('target="_blank"')
    expect(html).toContain('rel="noopener noreferrer"')
    expect(html).toMatch(/<mark[^>]*>data center<\/mark>/)
    expect(html).toContain('data-fit-extra')
  })
  it('lists at most five', () => {
    const html = renderToStaticMarkup(
      <NewsBlockView scopeLabel="National" status="ready" items={Array.from({ length: 8 }, (_, i) => item(i))} />,
    )
    expect(html.match(/<li/g)).toHaveLength(NEWS_MAX)
    expect(html).toContain('In the news · National')
  })
  it('escapes markup in a headline instead of rendering it', () => {
    const html = renderToStaticMarkup(
      <NewsBlockView scopeLabel="National" status="ready" items={[item(1, { title_marked: '<img src=x> <mark>data center</mark>' })]} />,
    )
    expect(html).not.toContain('<img')
  })
  it('says plainly when there is none', () => {
    const html = renderToStaticMarkup(<NewsBlockView scopeLabel="Tuscaloosa" status="ready" items={[]} />)
    expect(html).toContain('No local-government news found for Tuscaloosa yet.')
    expect(html).not.toContain('<li')
  })
})
