// /your-town asks which town with one box (#5601; what the box does is in utils/findYourTown.test.ts). Test places only.
// #4565: /money-and-talk with no town names what it shows; the links into it promise only what the page does.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import flyoutsSource from '../../data/homeQuickNavFlyouts.tsx?raw'
import exploreSource from '../../data/exploreActionPhases.ts?raw'
import appSource from '../../App.tsx?raw'
import finderSource from '../../components/place/FindTown.tsx?raw'
import lookSource from '../../utils/findYourTown.ts?raw'
import footerSource from '../../components/footerLinks.ts?raw'

const reader = vi.hoisted(() => ({ signedIn: false, location: null as object | null }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: null, isAuthenticated: reader.signedIn, isLoading: false }) }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: reader.location, setLocation: vi.fn() }), savedNow: () => null }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))

import { LOCATION_USE, LOOKING_KEEPS_NOTHING } from '../../components/place/FindTown'
import TownLayout from './TownLayout'
import YourTown, { chosenTownPath, yourTownDestination } from './YourTown'

function draw(at: string, seed?: [unknown[], unknown], el: JSX.Element = <YourTown />) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, retryOnMount: false } } })
  if (seed) qc.setQueryData(seed[0], seed[1])
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[at]}>{el}</MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Find your town (#5601)', () => {
  const html = draw('/your-town')
  it('is one box for a city, a county or a ZIP, with Use my location beside it', () => {
    expect(html).toMatch(/<h1[^>]*>Find your town<\/h1>/)
    expect(html).toContain('no account needed')
    expect(html.match(/<input/g)).toHaveLength(1)
    expect(html).toMatch(/<input[^>]*role="combobox"[^>]*aria-label="City, county or ZIP code"[^>]*data-testid="find-town-input"/)
    expect(html).toMatch(/<button type="button"[^>]*data-testid="find-town-location"/)
    expect(html).toContain('Use my location</button>')
  })
  it('says that looking follows nothing and turns on no email, and where the location goes', () => {
    expect(html).toContain(LOOKING_KEEPS_NOTHING)
    expect(html).toContain(LOCATION_USE)
  })
  it('asks for no email and no street address', () => {
    expect(html).not.toMatch(/type="email"|autocomplete="(email|street-address|postal-code)"/i)
    expect(html.split(/<[^>]*>/).join('')).not.toMatch(/street|your address/i)
  })
  it('is tall enough to press on a phone', () => {
    for (const control of html.match(/<(input|button)[^>]*>/g) ?? []) expect(control).toMatch(/min-h-\[4[48]px\]/)
  })
  it('moves on to Use my location with Tab: the list closes first, so focus is never lost in it', () => {
    expect(finderSource).toMatch(/e\.key === 'Escape' \|\| e\.key === 'Tab'\) return setOpen\(false\)/)
    expect(html.indexOf('find-town-input')).toBeLessThan(html.indexOf('find-town-location'))
  })
  it('keeps nothing: the page never sets the reader’s town, follows one or writes to the browser', () => {
    for (const src of [finderSource, lookSource]) {
      expect(src).not.toMatch(/usePlacePick|useSavedTown|setLocation|addRecent|localStorage|sessionStorage|useFollow|newsletter|\btrack\(/)
    }
  })
  it('says when we have no page for a place, and keeps the box', () => {
    const out = draw('/your-town?state=AL&city=Nowhere', [['place', 'by-name', 'AL', 'Nowhere'], null])
    expect(out).toContain('We don&#x27;t have a page for Nowhere, AL yet.')
    expect(out).toMatch(/<h1[^>]*>Find your town<\/h1>/)
    expect(out).toMatch(/<input[^>]*>/)
  })
  it('leaves every place one press away, in the footer', () => {
    expect(footerSource).toContain("'/jurisdictions'")
  })
})

describe('where a chosen town opens', () => {
  it('is its own page, or the tab the reader came for', () => {
    expect(chosenTownPath('/jurisdiction/testville_01', undefined, null)).toBe('/jurisdiction/testville_01')
    expect(chosenTownPath('/jurisdiction/testville_01', 'government', null)).toBe('/jurisdiction/testville_01/government')
    expect(chosenTownPath('/jurisdiction/testville_01', undefined, 'weekly')).toBe('/this-week/testville_01')
  })
  it('keeps the tab on the way through this page, and leaves the list of places alone', () => {
    expect(chosenTownPath('/your-town?state=AL&city=Testville', 'government', null)).toBe('/your-town?state=AL&city=Testville&tab=government')
    expect(chosenTownPath('/your-town?state=AL&city=Testville', undefined, null)).toBe('/your-town?state=AL&city=Testville')
    expect(chosenTownPath('/jurisdictions?state=AL', 'government', null)).toBe('/jurisdictions?state=AL')
  })
})

describe('YourTown asks for a town (#4565)', () => {
  it('names Money and talk, and what it shows, when no town is saved', () => {
    const out = draw(
      '/money-and-talk',
      undefined,
      <YourTown
        section="government"
        ask={{ title: 'Money and talk', line: "Pick your town to see each subject's share of its spending." }}
      />,
    )
    expect(out).toContain('data-testid="find-town"')
    expect(out).toMatch(/<h1[^>]*>Money and talk<\/h1>/)
    expect(out).toContain('share of its spending')
    expect(out).not.toContain('Find your town</h1>')
  })

  it('passes that ask on the /money-and-talk route', () => {
    expect(appSource).toMatch(/path="money-and-talk"[^\n]*ask=\{MONEY_AND_TALK_ASK\}/)
    expect(appSource).toContain("title: 'Money and talk'")
  })

  it('links into it without promising a budget watch or rhetoric checks (#4493)', () => {
    for (const src of [flyoutsSource, exploreSource]) {
      expect(src).not.toMatch(/Budget Watch|Budget Analysis|rhetoric|only talked about|line items shift/i)
    }
  })
})

describe('yourTownDestination (#4619)', () => {
  it('redirects ?tab=weekly to the town latest weekly edition', () => {
    expect(yourTownDestination('atlanta_1304000', undefined, 'weekly')).toBe('/this-week/atlanta_1304000')
    expect(yourTownDestination('place/with space', undefined, 'weekly')).toBe('/this-week/place%2Fwith%20space')
  })

  it('keeps an explicit section prop ahead of ?tab=weekly', () => {
    expect(yourTownDestination('atlanta_1304000', 'government', 'weekly')).toBe('/jurisdiction/atlanta_1304000/government')
  })

  it('opens known tabs and falls back to the front page for unknown tabs', () => {
    expect(yourTownDestination('atlanta_1304000', undefined, 'schools')).toBe('/jurisdiction/atlanta_1304000/schools')
    expect(yourTownDestination('atlanta_1304000', undefined, 'old-tab')).toBe('/jurisdiction/atlanta_1304000')
    expect(yourTownDestination('atlanta_1304000', undefined, null)).toBe('/jurisdiction/atlanta_1304000')
  })
})

// Owner, 2026-12-29 (#5628): "I am following only Tuscaloosa, it should show up under My Town".
describe('My Town for a reader who follows a town and has selected none', () => {
  const follow = (target_id: string, label: string) => ({ target_type: 'place', target_id, label, url: null, created_at: null, notify: true, place_type: 'city' })
  const key = ['follows', 'list', 'all']
  const look = (location: object | null, follows?: object[], at = '/your-town') => {
    Object.assign(reader, { signedIn: true, location })
    const html = draw(at, follows && [key, follows])
    Object.assign(reader, { signedIn: false, location: null })
    return html
  }
  const state = { state: 'AL', city: '', county: '', granularity: 'state' }
  it('opens the only town they follow, with a whole state saved or nothing', () => {
    for (const saved of [state, null]) expect(look(saved, [follow('testville_0100001', 'Testville')])).not.toContain('find-town')
  })
  it('asks all the same when they came to find another town (#5595)', () => {
    expect(look(state, [follow('testville_0100001', 'Testville')], '/your-town?find=1')).toContain('data-testid="find-town"')
  })
  it('asks when they follow two, with both to pick from; and waits while their follows are read', () => {
    const two = look(state, [follow('testville_0100001', 'Testville'), follow('otherton_1300002', 'Otherton')])
    expect(two).toContain('data-testid="find-town"')
    expect(two).toMatch(/data-testid="my-towns"[\s\S]*href="\/jurisdiction\/otherton_1300002"[\s\S]*href="\/jurisdiction\/testville_0100001"/)
    expect(look(state)).not.toContain('find-town')
  })
  it('has a row to move between them on a town’s page, on the same tab, with the town shown marked (#5776)', () => {
    const page = <Routes><Route path="/jurisdiction/:jurisdictionId/*" element={<TownLayout />} /></Routes>
    const on = (follows: object[]) => {
      Object.assign(reader, { signedIn: true, location: null })
      const html = draw('/jurisdiction/testville_0100001/meetings', [key, follows], page)
      Object.assign(reader, { signedIn: false, location: null })
      return html
    }
    const two = on([follow('testville_0100001', 'Testville'), follow('otherton_1300002', 'Otherton')])
    expect(two).toContain('href="/jurisdiction/otherton_1300002/meetings"')
    expect(two).toMatch(/<a[^>]*aria-current="page"[^>]*href="\/jurisdiction\/testville_0100001\/meetings"/)
    expect(on([follow('testville_0100001', 'Testville')])).not.toContain('my-towns')
  })
})
