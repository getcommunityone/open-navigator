import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

// #4576: the header's visible place control names the town a town page is about, not the saved town or "Find your
// town". Places here are test stand-ins, not anyone's data.
let saved: { state?: string; city?: string } | null = null
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: saved }) }))

import HeaderPlaceScope from './HeaderPlaceScope'

// Stands in for the header's section menu.
const nav = (current: 'town' | 'national' | null = null) => ({ current, href: (s: string) => `/#${s}`, go: () => () => {} })
const html = (path: string, pagePlace: { stateCode: string; city: string | null } | null) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <HeaderPlaceScope onPickPlace={() => {}} pagePlace={pagePlace} nav={nav(path === '/stories' ? 'national' : null)} />
    </MemoryRouter>,
  )

describe('HeaderPlaceScope on a town page (#4576, #5131)', () => {
  it('with nothing saved, names the page town and keeps the National half', () => {
    saved = null
    const h = html('/jurisdiction/123', { stateCode: 'MA', city: 'Salem' })
    expect(h).toContain('Salem, MA')
    expect(h).toContain('National')
  })

  it('with another town saved, names the page town, not the saved one', () => {
    saved = { state: 'MA', city: 'Boston' }
    const h = html('/this-week/123', { stateCode: 'MA', city: 'Salem' })
    expect(h).toContain('Salem, MA')
    expect(h).not.toContain('Boston')
  })

  it('does not call National your town because a town is saved (#5205)', () => {
    saved = { state: 'MA', city: 'Boston' }
    const h = html('/stories', null)
    expect(h).toMatch(/<a[^>]*data-side="national"[^>]*aria-current="true"|<a[^>]*aria-current="true"[^>]*data-side="national"/)
    expect(h).toContain('>Boston, MA</span>')
  })

  it('without a page town (still loading, or another page), falls back to the saved town', () => {
    saved = { state: 'MA', city: 'Boston' }
    expect(html('/jurisdiction/123', null)).toContain('Boston, MA')
  })
})
