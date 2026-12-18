// Release review v1.0.0-rc.1 (2026-12-18): About states aims as aims, in plain measured words (#4493), and says how many
// governments we hold from the real recording counts only.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import About from './About'

function render(coverage: object | null): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  qc.setQueryData(['coverage', 'recorded-meetings', '', ''], coverage)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <About />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

// The mission section's text, without markup (class names carry digits).
const mission = (html: string) =>
  html.slice(html.indexOf('id="mission"'), html.indexOf('id="impact"')).replace(/<[^>]+>/g, ' ').replace(/^[^>]*>/, '')

describe('About (release review)', () => {
  it('names the section What we aim to do, keeps the #impact anchor, and uses no loaded words', () => {
    const html = render(null)
    expect(html).toContain('What we aim to do')
    expect(html).toContain('id="impact"')
    expect(html).not.toContain('Our impact')
    expect(html).not.toMatch(/fight/i)
    expect(html).not.toContain('follows the cities, counties and school districts across the')
  })

  it('says how many governments we hold, from the real counts', () => {
    const html = render({ available: true, governments: 2781, meetings: 343338, states: 51, includes_dc: true })
    expect(mission(html)).toContain('2,781')
    expect(mission(html)).toContain('343,338')
    expect(mission(html)).toContain('50 states and DC')
  })

  it('shows no figure when the counts are unavailable', () => {
    expect(mission(render({ available: false }))).not.toMatch(/\d/)
  })
})
