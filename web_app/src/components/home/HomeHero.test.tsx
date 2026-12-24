// #4565: the top of home says who runs the site, without adding an element or moving the map (#4138).
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('./FindMyTown', () => ({ default: () => <div data-testid="find-my-town" /> }))
vi.mock('./HomeYourTown', () => ({ default: () => <div data-testid="home-your-town" /> }))

import HomeHero from './HomeHero'

const html = (town: Parameters<typeof HomeHero>[0]['town']) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HomeHero town={town} query="" />
    </MemoryRouter>,
  ).replace(/\s+/g, ' ')

describe('HomeHero', () => {
  it('says the site is free and from a nonprofit, in the existing subtitle', () => {
    const out = html(null)
    expect(out).toContain('ways to make your voice heard. Free, from CommunityOne, a nonprofit.')
    expect(out.match(/<p/g)).toHaveLength(1)
  })

  it("shows the reader's town when one is saved", () => {
    expect(html({ stateCode: 'AL', name: 'Testville' })).toContain('data-testid="home-your-town"')
  })
})
