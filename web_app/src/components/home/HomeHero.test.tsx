import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
vi.mock('./HomeYourTown', () => ({ default: () => <div data-testid="home-your-town" /> }))

import HomeHero from './HomeHero'

const html = (
  town: Parameters<typeof HomeHero>[0]['town'],
  topics?: Parameters<typeof HomeHero>[0]['topics'],
) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeHero town={town} query="" topics={topics} />
    </MemoryRouter>,
  ).replace(/\s+/g, ' ')

describe('HomeHero', () => {
  it('opens on a search-first question with live topic pills as Try chips when no town is chosen (#5138)', () => {
    const out = html(null, [
      { slug: 'data-centers', title: 'Data centers' },
      { slug: 'traffic-safety', title: 'Traffic safety' },
    ])
    expect(out).toContain('What is your local government deciding?')
    expect(out).toContain('free, from CommunityOne, a nonprofit.')
    expect(out).toContain('role="search"')
    expect(out).toContain('/search?q=Data%20centers')
    expect(out).toContain('/search?q=Traffic%20safety')
    expect(out).not.toContain('data-testid="home-your-town"')
  })

  it('falls back to default topic chips when live topics are empty', () => {
    const out = html(null, [])
    expect(out).toContain('/search?q=Data%20centers')
    expect(out).toContain('/search?q=Short-term%20rentals')
  })

  it("shows the reader's town first when one is picked, without the front door or repeated sections", () => {
    const out = html({ stateCode: 'AL', name: 'Testville' })
    expect(out).toContain('data-testid="home-your-town"')
    expect(out).not.toContain('home-doors')
    expect(out).not.toContain('role="search"')
  })
})
