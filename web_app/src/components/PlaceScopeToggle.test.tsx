import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { HeaderModes } from '../utils/headerPlace'
import { PlaceScopeToggle } from './PlaceScopeToggle'

// #5205: the header's Your Town | National switch, as markup. Places here are test stand-ins.
const html = (modes: HeaderModes) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <PlaceScopeToggle modes={modes} onPickPlace={() => {}} />
    </MemoryRouter>,
  )
const half = (h: string, side: string) => new RegExp(`<a[^>]*data-side="${side}"[^>]*>`).exec(h)![0]
const town = { stateCode: 'AL', city: 'Tuscaloosa' }

describe('PlaceScopeToggle (#5205)', () => {
  it('with no town: both halves, Your Town asks which one, and there is no town to change', () => {
    const h = html({ active: 'national', town: null })
    expect(half(h, 'place')).toContain('href="/your-town"')
    expect(h).toContain('>Your Town</span>')
    expect(half(h, 'national')).toContain('href="/stories"')
    expect(half(h, 'national')).toContain('aria-current="true"')
    expect(h).not.toContain('Change town')
  })

  it('with a town: names it, opens its page, and \u25be changes it', () => {
    const h = html({ active: 'place', town })
    expect(h).toContain('Your Town · Tuscaloosa, AL')
    expect(half(h, 'place')).toContain('href="/your-town?state=AL&amp;city=Tuscaloosa"')
    expect(half(h, 'place')).toContain('aria-current="true"')
    expect(half(h, 'national')).not.toContain('aria-current')
    expect(h).toMatch(/<button[^>]*aria-haspopup="dialog"[^>]*aria-label="Change town"/)
  })

  it('on a page about neither, lights neither half', () => {
    expect(html({ active: null, town })).not.toContain('aria-current')
  })
})
