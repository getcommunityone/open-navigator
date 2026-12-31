// Release review v1.0.0-rc.1 (2026-12-18): About states aims as aims, in plain measured words (#4493), and says how many
// governments we hold from the real recording counts only.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import About, { OWNERSHIP_STATEMENT } from './About'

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

// The mission itself, without markup (class names carry digits): the card under the heading.
const mission = (html: string) =>
  html.slice(html.indexOf('id="one-map"'), html.indexOf('</section>', html.indexOf('id="one-map"'))).replace(/<[^>]+>/g, ' ').replace(/^[^>]*>/, '')

describe('Our mission (/about)', () => {
  it('opens with our mission, then the facts, how to help, who we are and Donate (#5845)', () => {
    const html = render(null)
    expect(html.match(/<h1/g)).toHaveLength(1)
    const order = ['>Our mission</h1>', 'Start exploring', 'c1_strategic_plan.pdf', 'One map for every community', 'mission-facts', NEUTRAL_LINE, 'id="get-involved"', 'id="contact"', OWNERSHIP_STATEMENT, 'about-donate-link'].map((t) => html.indexOf(t))
    expect(order.every((at) => at >= 0)).toBe(true)
    expect(order).toEqual([...order].sort((a, b) => a - b))
  })

  it('keeps the #impact and #mission anchors for old links, uses no loaded words, and says nothing about AI', () => {
    const html = render(null)
    expect(html).toContain('id="impact"')
    expect(html).toContain('id="mission"')
    expect(html).not.toMatch(/fight/i)
    expect(html).not.toMatch(/\bAI\b/)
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
