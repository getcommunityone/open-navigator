import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import HomeHero from './HomeHero'

const html = (town: Parameters<typeof HomeHero>[0]['town']) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeHero town={town} query="" />
    </MemoryRouter>,
  ).replace(/\s+/g, ' ')

describe('HomeHero (search-first front door, #5138)', () => {
  it('opens on a calm search-first question with example links when no town is chosen', () => {
    const out = html(null)
    expect(out).toContain('What is your local government deciding?')
    expect(out).toContain('free, from CommunityOne, a nonprofit.')
    expect(out).toContain('role="search"')
    expect(out).toContain('/search?q=data%20centers')
    expect(out).toContain('/search?q=rezoning')
    expect(out).toContain('/search?q=traffic%20safety')
    expect(out).toContain('/search?q=short-term%20rentals')
  })

  it('does not hijack / with an empty weekly block when a town is saved', () => {
    expect(html({ stateCode: 'GA', name: 'Atlanta' })).toBe('')
  })
})
