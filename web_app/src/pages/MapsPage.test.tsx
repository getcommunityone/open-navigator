// @vitest-environment node
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { routeMeta } from '../utils/routeMeta'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: [] })) } }))
vi.mock('../components/SiteHeader', () => ({ default: () => null }))
vi.mock('../components/SiteFooter', () => ({ default: () => null }))
vi.mock('../components/AuthErrorBanner', () => ({ default: () => null }))

import MapsPage from './MapsPage'

describe('/maps', () => {
  it('is a route of the app, with its own page title', () => {
    expect(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8')).toContain('<Route path="/maps" element={<MapsPage />} />')
    expect(routeMeta('/maps').page).toBe('Data stories and more maps')
  })

  // #5510: the Maps tab opens the map explorer, so that page is the one named Maps. No two pages share the title.
  it('leaves the name Maps to the page the Maps tab opens', () => {
    expect(routeMeta('/data-explorer/map/us/2024/median_household_income').page).toBe('Maps')
    expect(routeMeta('/maps').title).not.toBe(routeMeta('/data-explorer/map/us/2024/median_household_income').title)
  })

  it('holds the data map, the Data Stories and the other national maps', () => {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter initialEntries={['/maps']}>
          <MapsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    // Named for screen readers; on screen the first section's own "Data Stories" heading leads the page.
    expect(html).toContain('<h1 class="sr-only">Data stories and more maps</h1>')
    expect(html).not.toContain('>Maps</h1>')
    expect(html).toContain('Data map')
    expect(html).toContain('Data Stories')
    expect(html).toContain('href="/decisions-map"')
    expect(html).toContain('For information and research only')
  })
})
