import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import PlaceNewsList from './PlaceNewsList'
import type { NewsItem } from '../../api/news'

const feed: NewsItem = {
  news_story_id: 's1',
  news_item_id: 'n1',
  title: 'Council delays data center vote',
  title_marked: 'Council delays <mark>data center</mark> vote',
  url: 'https://news.example/a',
  url_kind: 'article',
  publisher: 'Example Times',
  story_at: '2026-12-01T00:00:00Z',
  story_at_precision: 'exact',
  state_code: 'AL',
}

const local: NewsItem = {
  ...feed,
  news_story_id: 'l1',
  title: 'City Council delays budget vote',
  url: 'https://patch.com/alabama/tuscaloosa/council-delays-budget-vote',
  source: 'ia_local_news',
  publisher: 'Tuscaloosa, AL Patch',
  story_at: '2026-12-15T10:10:10Z',
  story_at_precision: 'about',
  archive_url: 'https://web.archive.org/web/20261215101010/https://patch.com/alabama/tuscaloosa',
}

describe('PlaceNewsList (#4916)', () => {
  it('links a news-site story to its page and to the Internet Archive copy', () => {
    const html = renderToStaticMarkup(<PlaceNewsList items={[local]} />)
    expect(html).toContain('href="https://patch.com/alabama/tuscaloosa/council-delays-budget-vote"')
    expect(html).toContain('data-testid="news-archive-link"')
    expect(html).toContain('href="https://web.archive.org/web/20261215101010/https://patch.com/alabama/tuscaloosa"')
    expect(html).toContain('Tuscaloosa, AL Patch · about Dec 15, 2026')
  })

  it('shows no archive link for a story without one', () => {
    const html = renderToStaticMarkup(<PlaceNewsList items={[feed]} />)
    expect(html).not.toContain('news-archive-link')
    expect(html).toContain('Example Times · Dec 1, 2026')
  })
})
