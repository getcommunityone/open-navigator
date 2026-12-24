import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import PageBreadcrumb from './PageBreadcrumb'

describe('PageBreadcrumb (#5177)', () => {
  it('renders a uniform Breadcrumb nav with linked ancestors and aria-current on the leaf', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <PageBreadcrumb
          testId="test-crumbs"
          items={[
            { label: 'Home', to: '/?state=AL&city=Tuscaloosa' },
            { label: 'Topics / Stories', to: '/stories' },
            { label: 'Alabama', to: '/stories?state=AL' },
            { label: 'Tuscaloosa' },
          ]}
        />
      </MemoryRouter>,
    )
    expect(html).toContain('aria-label="Breadcrumb"')
    expect(html).toContain('data-testid="test-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories"[^>]*>Topics \/ Stories<\/a>/)
    expect(html).toMatch(/<a[^>]*href="\/stories\?state=AL"[^>]*>Alabama<\/a>/)
    expect(html).toMatch(/aria-current="page"[^>]*>Tuscaloosa<\/span>/)
    expect(html.match(/aria-current="page"/g)).toHaveLength(1)
    // A chevron separates levels, so the section name `Topics / Stories` doesn't read as two levels.
    expect(html.match(/<span aria-hidden="true"[^>]*>›<\/span>/g)).toHaveLength(3)
  })

  it('returns nothing when given an empty list', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <PageBreadcrumb items={[]} />
      </MemoryRouter>,
    )
    expect(html).toBe('')
  })
})
