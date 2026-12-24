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
  it('renders nothing with no town, so home opens on the map', () => {
    expect(html(null)).toBe('')
  })

  it("shows the reader's town first when one is picked, without repeating the header's sections", () => {
    const out = html({ stateCode: 'AL', name: 'Testville' })
    expect(out).toContain('data-testid="home-your-town"')
    expect(out).not.toContain('home-doors')
  })
})
