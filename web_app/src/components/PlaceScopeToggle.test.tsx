import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { HeaderPlace } from '../utils/headerPlace'
import { PlaceScopeToggle } from './PlaceScopeToggle'

// #5205, #5385: the header's Feed | Your Town | Maps menu items, as markup. Places here are test stand-ins.
// Stands in for the header's section menu.
const nav = (current: 'town' | 'maps' | null = null) => ({ current, href: (s: string) => `/#${s}`, go: () => () => {} })
const html = (town: HeaderPlace | null, current: 'town' | 'maps' | null = null) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <PlaceScopeToggle town={town} onPickPlace={() => {}} nav={nav(current)} />
    </MemoryRouter>,
  )
const half = (h: string, side: string) => new RegExp(`<a[^>]*data-side="${side}"[^>]*>`).exec(h)![0]
const town = { stateCode: 'AL', city: 'Tuscaloosa' }

describe('PlaceScopeToggle (#5205)', () => {
  it('with no town: Feed, Your Town and Maps; Your Town asks which one, and there is no town to change', () => {
    const h = html(null, 'maps')
    expect(half(h, 'place')).toContain('href="/#town"')
    expect(h).toContain('>Your Town</span>')
    expect(half(h, 'feed')).toContain('href="/#feed"')
    expect(half(h, 'maps')).toContain('href="/#maps"')
    expect(half(h, 'maps')).toContain('aria-current="true"')
    expect(h).not.toContain('Change town')
  })

  it('with a town: names it, opens its page, and \u25be changes it', () => {
    const h = html(town, 'town')
    expect(h).toContain('>Tuscaloosa, AL</span>')
    expect(half(h, 'place')).toContain('href="/#town"')
    expect(half(h, 'place')).toContain('aria-current="true"')
    expect(half(h, 'maps')).not.toContain('aria-current')
    expect(h).toMatch(/<button[^>]*aria-haspopup="dialog"[^>]*aria-label="Change town"/)
  })

  it('on a page about neither, lights nothing when no section is reached', () => {
    expect(html(town)).not.toContain('aria-current')
  })
})
