import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import { nonprofitQuery, placeFromLink } from '../utils/nonprofitPlace'

vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))

import Nonprofits, { NonprofitName } from './Nonprofits'

const html = (url: string) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[url]}>
      <Nonprofits />
    </MemoryRouter>,
  )

describe('Nonprofits (#4353)', () => {
  it('starts from the place in the link', () => {
    expect(html('/nonprofits?state=GA&city=Athens')).toContain('value="Athens, GA"')
    expect(html('/nonprofits?state=ga')).toContain('value="GA"')
  })

  it('asks for a place when it has none, and never urges readers to act', () => {
    const page = html('/nonprofits')
    expect(page).toContain('Enter a city and state, or a state')
    expect(page).toContain('City and state, or a state')
    expect(page).toContain('placeholder="For example, Athens, GA or GA"')
    expect(page).not.toContain('value="Athens, GA"')
    expect(page).toContain(NEUTRAL_LINE)
    expect(page).not.toMatch(/mobiliz|pressure|veto|dental/i)
  })

  it('reads a place only when it names a state', () => {
    expect(placeFromLink({ state: 'AL', city: 'Tuscaloosa' })).toBe('Tuscaloosa, AL')
    expect(placeFromLink({ state: '', city: 'Tuscaloosa' })).toBe('')
    expect(placeFromLink(null)).toBe('')
  })

  it('searches a city, or a whole state, with no keyword or category', () => {
    expect(nonprofitQuery(' Athens, GA ')).toBe('location=Athens%2C+GA')
    expect(nonprofitQuery('ga')).toBe('location=&state=GA')
  })

  it('links a nonprofit to its page here only when we have one (#4409)', () => {
    const linked = renderToStaticMarkup(
      <MemoryRouter>
        <NonprofitName org={{ name: 'Test Food Bank', master_org_id: '990000001' }} />
      </MemoryRouter>,
    )
    expect(linked).toContain('href="/organizations/990000001"')
    const plain = renderToStaticMarkup(
      <MemoryRouter>
        <NonprofitName org={{ name: 'Test Shelter', master_org_id: null }} />
      </MemoryRouter>,
    )
    expect(plain).toContain('Test Shelter')
    expect(plain).not.toContain('<a')
  })
})
