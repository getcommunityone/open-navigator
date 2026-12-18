// /your-town asks which town with the ZIP or city box itself (release review v1.0.0-rc.1, 2026-12-18). Test places only.
// #4565: /money-and-talk with no town names what it shows; the links into it promise only what the page does.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import flyoutsSource from '../../data/homeQuickNavFlyouts.tsx?raw'
import exploreSource from '../../data/exploreActionPhases.ts?raw'
import appSource from '../../App.tsx?raw'

vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null, setLocation: vi.fn() }) }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))

import YourTown, { yourTownDestination } from './YourTown'

function draw(at: string, seed?: [unknown[], unknown], el: JSX.Element = <YourTown />) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } })
  if (seed) qc.setQueryData(seed[0], seed[1])
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[at]}>{el}</MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Pick your town', () => {
  it('has the find box itself, not a button that opens another one, and still links to every place', () => {
    const html = draw('/your-town')
    expect(html).toContain('data-testid="pick-your-town"')
    expect(html).toContain('Pick your town')
    expect(html).toMatch(/<input[^>]*>/)
    expect(html).toMatch(/type="submit"[^>]*>Find your town</)
    expect(html).toContain('href="/jurisdictions"')
  })
  it('says when we have no page for a place, and keeps the box', () => {
    const html = draw('/your-town?state=AL&city=Nowhere', [['place', 'by-name', 'AL', 'Nowhere'], null])
    expect(html).toContain('We don&#x27;t have a page for Nowhere, AL yet.')
    expect(html).toMatch(/<input[^>]*>/)
  })
})

describe('YourTown asks for a town (#4565)', () => {
  it('names Money and talk, and what it shows, when no town is saved', () => {
    const out = draw(
      '/money-and-talk',
      undefined,
      <YourTown
        section="government"
        ask={{ title: 'Money and talk', line: "Pick your town to see each subject's share of its spending." }}
      />,
    )
    expect(out).toContain('data-testid="pick-your-town"')
    expect(out).toMatch(/<h1[^>]*>Money and talk<\/h1>/)
    expect(out).toContain('share of its spending')
    expect(out).not.toContain('Pick your town</h1>')
  })

  it('passes that ask on the /money-and-talk route', () => {
    expect(appSource).toMatch(/path="money-and-talk"[^\n]*ask=\{MONEY_AND_TALK_ASK\}/)
    expect(appSource).toContain("title: 'Money and talk'")
  })

  it('still says Pick your town on /your-town', () => {
    expect(draw('/your-town')).toMatch(/<h1[^>]*>Pick your town<\/h1>/)
  })

  it('links into it without promising a budget watch or rhetoric checks (#4493)', () => {
    for (const src of [flyoutsSource, exploreSource]) {
      expect(src).not.toMatch(/Budget Watch|Budget Analysis|rhetoric|only talked about|line items shift/i)
    }
  })
})

describe('yourTownDestination (#4619)', () => {
  it('redirects ?tab=weekly to the town latest weekly edition', () => {
    expect(yourTownDestination('atlanta_1304000', undefined, 'weekly')).toBe('/this-week/atlanta_1304000')
    expect(yourTownDestination('place/with space', undefined, 'weekly')).toBe('/this-week/place%2Fwith%20space')
  })

  it('keeps an explicit section prop ahead of ?tab=weekly', () => {
    expect(yourTownDestination('atlanta_1304000', 'government', 'weekly')).toBe('/jurisdiction/atlanta_1304000/government')
  })

  it('opens known tabs and falls back to the front page for unknown tabs', () => {
    expect(yourTownDestination('atlanta_1304000', undefined, 'schools')).toBe('/jurisdiction/atlanta_1304000/schools')
    expect(yourTownDestination('atlanta_1304000', undefined, 'old-tab')).toBe('/jurisdiction/atlanta_1304000')
    expect(yourTownDestination('atlanta_1304000', undefined, null)).toBe('/jurisdiction/atlanta_1304000')
  })
})
