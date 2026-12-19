import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const titleCalls: Array<string | null | undefined> = []

vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/home/FindMyTown', () => ({ default: () => <div data-testid="find-my-town" /> }))
vi.mock('../utils/useDocumentTitle', () => ({
  useDocumentTitle: (page?: string | null) => {
    titleCalls.push(page)
  },
}))

const { default: NotFound } = await import('./NotFound')

describe('NotFound', () => {
  it('sets the document title to Page Not Found, uses brand teal, includes FindMyTown and recovery links', () => {
    titleCalls.length = 0
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <NotFound />
      </MemoryRouter>,
    )
    expect(titleCalls.length).toBeGreaterThan(0)
    expect(new Set(titleCalls)).toEqual(new Set(['Page Not Found']))
    expect(html).toContain('404')
    expect(html).toContain('Page Not Found')
    expect(html).not.toContain('Error Code: 404')
    expect(html).toContain('data-testid="find-my-town"')
    expect(html).toContain('Home')
    expect(html).toContain('Go back to the front page')
    expect(html).not.toContain('Find your town')
    expect(html).toContain('Search')
    expect(html).toContain('Take action')
    expect(html).toContain('Explore the numbers')
    expect(html).toContain('href="/about"')
    expect(html).toContain('About CommunityOne')
    expect(html).toContain('href="/chat"')
    expect(html).toContain('contact support')
    expect(html).not.toContain('documentation')
    expect(html).not.toMatch(/blue-\d{2,3}/)
    expect(html).not.toContain('w-64 h-64')
  })
})
