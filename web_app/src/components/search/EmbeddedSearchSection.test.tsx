import { readFileSync } from 'node:fs'
import { describe, expect, it, vi, afterEach } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import EmbeddedSearchSection from './EmbeddedSearchSection'
import { scrollBehavior } from '../../hooks/useScrollToHash'

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('EmbeddedSearchSection (#5277)', () => {
  it('renders #search section with explicit town scope label', () => {
    const qc = new QueryClient()
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <EmbeddedSearchSection
            scopeLabel="Tuscaloosa, AL"
            stateCode="AL"
            city="Tuscaloosa"
            heading="Search in Tuscaloosa"
          />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('id="search"')
    expect(html).toContain('data-testid="embedded-search"')
    expect(html).toContain('Tuscaloosa, AL')
    expect(html).toContain('Search in Tuscaloosa')
  })

  it('respects prefers-reduced-motion in scrollBehavior', () => {
    vi.stubGlobal('window', {
      matchMedia: () => ({ matches: true }),
    })
    expect(scrollBehavior()).toBe('auto')

    vi.stubGlobal('window', {
      matchMedia: () => ({ matches: false }),
    })
    expect(scrollBehavior()).toBe('smooth')
  })

  it('is mounted at the bottom of TownFrontPage and DataStories', () => {
    const town = readFileSync(new URL('../../pages/town/TownFrontPage.tsx', import.meta.url), 'utf8')
    const stories = readFileSync(new URL('../../pages/DataStories.tsx', import.meta.url), 'utf8')
    expect(town).toContain('<EmbeddedSearchSection')
    expect(stories).toContain('<EmbeddedSearchSection')
  })

  it('redirects /search to /stories#search in App.tsx', () => {
    const app = readFileSync(new URL('../../App.tsx', import.meta.url), 'utf8')
    expect(app).toContain('<SearchRedirect />')
    expect(app).toContain('`/stories${search}#search`')
  })
})
