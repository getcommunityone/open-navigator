import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

// #4576: the header's visible place control names the town a town page is about, not the saved town or "Find your
// town". Places here are test stand-ins, not anyone's data.
let saved: { state?: string; city?: string } | null = null
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: saved }) }))

import HeaderPlaceScope from './HeaderPlaceScope'

const html = (path: string, pagePlace: { stateCode: string; city: string | null } | null) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <HeaderPlaceScope onPickPlace={() => {}} pagePlace={pagePlace} />
    </MemoryRouter>,
  )

describe('HeaderPlaceScope on a town page (#4576, #5131)', () => {
  it('with nothing saved, names the page town and keeps the National toggle instead of "All U.S."', () => {
    saved = null
    const h = html('/jurisdiction/123', { stateCode: 'MA', city: 'Salem' })
    expect(h).toContain('Salem, MA')
    expect(h).not.toContain('All U.S.')
    expect(h).not.toContain('Find your town')
    expect(h).toContain('National')
  })

  it('with another town saved, names the page town, not the saved one', () => {
    saved = { state: 'MA', city: 'Boston' }
    const h = html('/this-week/123', { stateCode: 'MA', city: 'Salem' })
    expect(h).toContain('Salem, MA')
    expect(h).not.toContain('Boston')
  })

  it('without a page town (still loading, or another page), falls back to the saved town', () => {
    saved = { state: 'MA', city: 'Boston' }
    expect(html('/jurisdiction/123', null)).toContain('Boston, MA')
  })
})
