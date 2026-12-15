import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { PlacesHandoff } from './PlacesHandoff'

const html = (el: JSX.Element) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>)

describe('PlacesHandoff (#646)', () => {
  it('banner links to Places with the carried query and state', () => {
    const out = html(<PlacesHandoff mode="banner" q="Tuscaloosa" state="AL" />)
    expect(out).toContain('Browse all places →')
    expect(out).toContain('href="/jurisdictions?q=Tuscaloosa&amp;state=AL"')
  })

  it('empty state names the query and links with it', () => {
    const out = html(<PlacesHandoff mode="empty" q="Smallville" />)
    expect(out).toContain('No places matched “Smallville” in search.')
    expect(out).toContain('Browse Places for “Smallville” →')
    expect(out).toContain('href="/jurisdictions?q=Smallville"')
  })
})
