// #4565: /money-and-talk with no town names what it shows; the links into it promise only what the page does.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import flyoutsSource from '../../data/homeQuickNavFlyouts.tsx?raw'
import exploreSource from '../../data/exploreActionPhases.ts?raw'
import appSource from '../../App.tsx?raw'

vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))

import YourTown from './YourTown'

const html = (el: JSX.Element, url: string) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={[url]}>{el}</MemoryRouter>
    </QueryClientProvider>,
  )

describe('YourTown asks for a town (#4565)', () => {
  it('names Money and talk, and what it shows, when no town is saved', () => {
    const out = html(
      <YourTown
        section="government"
        ask={{ title: 'Money and talk', line: "Pick your town to see each subject's share of its spending." }}
      />,
      '/money-and-talk',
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
    expect(html(<YourTown />, '/your-town')).toMatch(/<h1[^>]*>Pick your town<\/h1>/)
  })

  it('links into it without promising a budget watch or rhetoric checks (#4493)', () => {
    for (const src of [flyoutsSource, exploreSource]) {
      expect(src).not.toMatch(/Budget Watch|Budget Analysis|rhetoric|only talked about|line items shift/i)
    }
  })
})
