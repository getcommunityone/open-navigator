import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
vi.mock('./HomeYourTown', () => ({ default: () => <div data-testid="home-your-town" /> }))

import HomeHero, { searchPath } from './HomeHero'

const html = (
  town: Parameters<typeof HomeHero>[0]['town'],
  topics?: Parameters<typeof HomeHero>[0]['topics'],
  query = '',
) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeHero town={town} query={query} topics={topics} />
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
    expect(out).toContain('/?q=Data+centers#search')
    expect(out).toContain('/?q=Traffic+safety#search')
    expect(out).not.toContain('data-testid="home-your-town"')
  })

  it('falls back to default topic chips when live topics are empty', () => {
    const out = html(null, [])
    expect(out).toContain('/?q=Data+centers#search')
    expect(out).toContain('/?q=Short-term+rentals#search')
  })

  it('keeps the place in the Try chips and the data stories link (#5138)', () => {
    const out = html(null, [], '?state=AL')
    expect(out).toContain('href="/?state=AL&amp;q=Data+centers#search"')
    expect(out).toContain('href="/stories?state=AL"')
    expect(out).toContain('Explore data stories')
  })

  it('keeps the place in a typed search (#5138)', () => {
    expect(searchPath('?state=AL', ' zoning & parks ')).toBe('/?state=AL&q=zoning+%26+parks#search')
    expect(searchPath('?state=AL&city=Testville', 'water')).toBe('/?state=AL&city=Testville&q=water#search')
    expect(searchPath('?state=AL', '  ')).toBe('/?state=AL#search')
    expect(searchPath('', '')).toBe('/#search')
  })

  it('has one h1 with no town', () => {
    expect(html(null).match(/<h1[\s>]/g)).toHaveLength(1)
  })

  it("shows the reader's town first when one is picked, without the front door or repeated sections", () => {
    const out = html({ stateCode: 'AL', name: 'Testville' })
    expect(out).toContain('data-testid="home-your-town"')
    expect(out).not.toContain('home-doors')
    expect(out).not.toContain('role="search"')
  })
})
