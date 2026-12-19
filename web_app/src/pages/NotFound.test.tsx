import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const titleCalls: Array<string | null | undefined> = []

vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../utils/useDocumentTitle', () => ({
  useDocumentTitle: (page?: string | null) => {
    titleCalls.push(page)
  },
}))

const { default: NotFound } = await import('./NotFound')

describe('NotFound', () => {
  it('sets the document title to Page Not Found and omits the duplicate footer code line', () => {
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
  })
})
