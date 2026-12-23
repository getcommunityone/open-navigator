import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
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

describe('HomeHero (search-first front door, #5138)', () => {
  it('opens on a calm search-first question with live topic pills as Try chips when no town is chosen', () => {
    const out = html(null, [
      { slug: 'data-centers', title: 'Data centers' },
      { slug: 'traffic-safety', title: 'Traffic safety' },
    ])
    expect(out).toContain('What is your local government deciding?')
    expect(out).toContain('free, from CommunityOne, a nonprofit.')
    expect(out).toContain('role="search"')
    expect(out).toContain('/search?q=Data%20centers')
    expect(out).toContain('/search?q=Traffic%20safety')
  })

  it('falls back to default topic chips when live topics are empty', () => {
    const out = html(null, [])
    expect(out).toContain('/search?q=Data%20centers')
    expect(out).toContain('/search?q=Short-term%20rentals')
  })

  it('does not hijack / with an empty weekly block when a town is saved', () => {
    expect(html({ stateCode: 'GA', name: 'Atlanta' })).toBe('')
  })
})
