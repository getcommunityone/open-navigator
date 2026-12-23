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
  it('renders nothing on National view so home opens straight onto the tile map with no ZIP wall', () => {
    expect(html(null)).toBe('')
  })

  it('renders nothing when a town is saved so Your Town never hijacks the top of / with an empty week', () => {
    expect(html({ stateCode: 'GA', name: 'Atlanta' })).toBe('')
  })
})
