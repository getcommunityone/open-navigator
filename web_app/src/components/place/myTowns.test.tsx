// @vitest-environment node
// Every place and person here is a test stand-in.
import type { ReactElement, ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { LocationData } from '../../contexts/LocationContext'
import { accountTownId, rememberAccountTownId } from '../../contexts/accountTown'
import type { FollowItem } from '../../lib/follows'
import { followKeys } from '../../lib/follows'
import { useMyTowns, useSwitchTown } from '../../hooks/useMyTowns'
import type { MyTown, NamedTown } from '../../utils/myTowns'
import { favoritePlacesKey } from '../../lib/favoritePlaces'
import LocationPickerDialog from '../LocationPickerDialog'
import MakeMyTown, { makeMyTownView } from './MakeMyTown'
import { MyTownsRowView, townHref } from './MyTownsRow'

const at = vi.hoisted(() => ({
  signedIn: false, user: null as object | null, location: null as LocationData | null,
  fetchPlace: vi.fn(), setLocation: vi.fn<(loc: unknown, opts?: unknown) => Promise<boolean>>(async () => true),
}))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: at.user, isAuthenticated: at.signedIn, isLoading: false }) }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: at.location, setLocation: at.setLocation }), savedNow: () => at.location }))
vi.mock('../../api/places', () => ({ fetchPlace: at.fetchPlace }))

const place = { jurisdiction_id: 'otherton_1300002', jurisdiction_type: 'city', name: 'Otherton', state_code: 'GA', state: 'Georgia', shares_city_name: false }
const follow = (target_id: string, label: string): FollowItem => ({ target_type: 'place', target_id, label, url: null, created_at: null, notify: true, place_type: 'city' })
const testville: LocationData = { state: 'AL', city: 'Testville', county: 'Test County', jurisdiction_id: 'testville_0100001' }
const others = [follow('farside_2500003', 'Farside'), follow('otherton_1300002', 'Otherton')]

function draw(node: ReactNode, follows: FollowItem[] = [], savedPlaces: object[] = []) {
  const qc = new QueryClient()
  qc.setQueryData(followKeys.list(), follows)
  qc.setQueryData(favoritePlacesKey, { places: savedPlaces, limit: 10 })
  return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
}
const Names = () => <p>{useMyTowns().towns.map((t) => `${t.label}${t.active ? '*' : ''}`).join(' | ')}</p>
/** The hook's own function and list, taken out of a drawing. */
function hook(follows: FollowItem[]) {
  let got!: { towns: MyTown[]; switchTo: (t: MyTown) => void }
  const Take = () => {
    got = { towns: useMyTowns().towns, switchTo: useSwitchTown() }
    return null
  }
  draw(<Take />, follows)
  return { ...got, town: (label: string) => got.towns.find((t) => t.label === label)! }
}

const store = new Map<string, string>()
beforeEach(() => {
  Object.assign(at, { signedIn: false, user: null, location: null })
  at.fetchPlace.mockReset().mockResolvedValue(null)
  at.setLocation.mockReset().mockImplementation(async (loc: unknown) => {
    at.location = loc as LocationData
    return true
  })
  store.clear()
  vi.stubGlobal('localStorage', { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v), removeItem: (k: string) => void store.delete(k) })
})

describe('the row of the reader’s towns (#5524)', () => {
  const town = (id: string | undefined, name: string, stateCode: string, active = false): MyTown => ({ id, name, stateCode, label: `${name}, ${stateCode}`, active, county: false })
  const towns = [town('a_0100001', 'Testville', 'AL', true), town('b_1300002', 'Otherton', 'GA')]
  const tab = (id: string) => `/jurisdiction/${id}/meetings`
  it('links each town’s same tab, says which is active, and is 44 pixels high', () => {
    const html = draw(<MyTownsRowView towns={towns} hrefOf={tab} onSwitch={() => {}} />)
    expect(html).toContain('href="/jurisdiction/b_1300002/meetings"')
    expect(html.match(/aria-current="true"/g)).toHaveLength(1)
    expect(html.slice(html.indexOf('aria-current="true"'), html.indexOf('b_1300002'))).toContain('Testville, AL')
    expect(html.match(/min-h-\[44px\]/g)).toHaveLength(2)
  })
  it('marks the town the page is about, not the reader’s active one, and none on a town that isn’t theirs (#5776)', () => {
    const on = (shown: NamedTown) => draw(<MyTownsRowView towns={towns} hrefOf={tab} onSwitch={() => {}} shown={shown} />)
    const other = on({ id: 'b_1300002', name: 'Otherton', stateCode: 'GA' })
    expect(other.match(/aria-current="page"/g)).toHaveLength(1)
    expect(other.slice(other.indexOf('aria-current="page"'))).toContain('Otherton, GA')
    expect(other.slice(other.indexOf('aria-current="page"'))).not.toContain('Testville, AL')
    expect(on({ id: 'c_2500003', name: 'Farside', stateCode: 'MA' })).not.toContain('aria-current')
  })
  it('isn’t there for one town', () => {
    expect(draw(<MyTownsRowView towns={towns.slice(0, 1)} hrefOf={tab} onSwitch={() => {}} />)).toBe('')
  })
  it('opens a town whose id isn’t known by its name', () => {
    expect(townHref(town(undefined, 'Test City', 'AL'), tab)).toBe('/your-town?state=AL&city=Test+City')
  })
  it('switches on a plain press only: a new tab is a look, not a change of town', () => {
    const onSwitch = vi.fn()
    const links: ReactElement<{ onClick?: (e: object) => void; to?: string }>[] = []
    const walk = (n: ReactNode): void => {
      if (Array.isArray(n)) return n.forEach(walk)
      if (!n || typeof n !== 'object' || !('props' in n)) return
      const el = n as ReactElement<{ children?: ReactNode; onClick?: (e: object) => void; to?: string }>
      if (el.props.to) links.push(el)
      walk(el.props.children)
    }
    walk(MyTownsRowView({ towns, hrefOf: tab, onSwitch }))
    const click = { button: 0, metaKey: false, ctrlKey: false, shiftKey: false, altKey: false }
    for (const other of [{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { button: 1 }]) links[1]!.props.onClick!({ ...click, ...other })
    expect(onSwitch).not.toHaveBeenCalled()
    links[1]!.props.onClick!(click)
    expect(onSwitch).toHaveBeenCalledWith(towns[1])
  })
})

describe('which towns are the reader’s', () => {
  it('signed out it is the one town, and nothing is asked', () => {
    at.location = testville
    expect(draw(<Names />, others)).toBe('<p>Testville, AL*</p>')
    expect(at.fetchPlace).not.toHaveBeenCalled()
  })
  it('signed in it is the selected town and the places followed, at once and with no request; the account’s only while none is selected (#5628)', () => {
    Object.assign(at, { signedIn: true, user: { state: 'AL', city: 'Testville' }, location: { state: 'GA', city: 'Otherton', county: '', jurisdiction_id: 'otherton_1300002' } })
    expect(draw(<Names />, others)).toBe('<p>Otherton, GA* | Farside, MA</p>')
    at.location = null
    expect(draw(<Names />, others)).toBe('<p>Testville, AL | Otherton, GA | Farside, MA</p>')
    expect(at.fetchPlace).not.toHaveBeenCalled()
  })
})

describe('making another town active', () => {
  beforeEach(() => Object.assign(at, { signedIn: true, user: { state: 'AL', city: 'Testville', county: 'Test County', school_board: 'Test Board' }, location: testville }))
  it('is done at once, in this browser only, and the account’s town comes back as the account has it', () => {
    const h = hook(others)
    h.switchTo(h.town('Otherton, GA'))
    expect(at.setLocation.mock.calls).toEqual([[{ state: 'GA', city: 'Otherton', county: '', jurisdiction_id: 'otherton_1300002' }]])
    at.location = null
    const back = hook(others).town('Testville, AL')
    expect(back).toMatchObject({ id: 'testville_0100001', active: false })
    hook(others).switchTo(back)
    expect(at.location).toEqual({ ...testville, school_board: 'Test Board' })
  })
  it('adds the county once the record is read, but never over a town pressed since', async () => {
    let answer!: (p: object) => void
    at.fetchPlace.mockImplementationOnce(() => new Promise((r) => { answer = r }))
    const h = hook(others)
    h.switchTo(h.town('Otherton, GA'))
    h.switchTo(h.town('Farside, MA'))
    answer({ ...place, county_name: 'Other County' })
    await new Promise((r) => setTimeout(r))
    expect(at.location).toMatchObject({ city: 'Farside' })
    at.fetchPlace.mockResolvedValue({ ...place, county_name: 'Other County' })
    const again = hook(others)
    again.switchTo(again.town('Otherton, GA'))
    await new Promise((r) => setTimeout(r))
    expect(at.location).toEqual({ state: 'GA', city: 'Otherton', county: 'Other County', jurisdiction_id: 'otherton_1300002' })
  })
  it('stands when the record can’t be read', async () => {
    at.fetchPlace.mockRejectedValue(new Error('down'))
    const h = hook(others)
    h.switchTo(h.town('Otherton, GA'))
    await new Promise((r) => setTimeout(r))
    expect(at.location).toMatchObject({ city: 'Otherton' })
  })
  it('a press on the active town changes nothing', () => {
    const h = hook(others)
    h.switchTo(h.town('Testville, AL'))
    expect(at.setLocation).not.toHaveBeenCalled()
  })
})

it('the account’s town id is remembered for that town only', () => {
  rememberAccountTownId('AL', 'Testville', 'testville_0100001')
  expect([accountTownId('AL', 'testville'), accountTownId('AL', 'Otherton'), accountTownId('GA', 'Testville')]).toEqual(['testville_0100001', undefined, undefined])
  store.set('account_town_id', 'not json')
  expect(accountTownId('AL', 'Testville')).toBeUndefined()
})

describe('the picker', () => {
  const favourite = (jurisdiction_id: string, name: string) => ({ jurisdiction_id, name, state_code: 'GA', state: 'Georgia', created_at: null })
  const picker = (follows: FollowItem[]) => draw(<LocationPickerDialog open onClose={() => {}} current="Testville, AL" onPicked={() => undefined} />, follows, [favourite('otherton_1300002', 'Otherton'), favourite('elsewhere_1300009', 'Elsewhere')])
  beforeEach(() => Object.assign(at, { signedIn: true, user: { state: 'AL', city: 'Testville' }, location: testville }))
  it('lists the towns first with the selected one marked, then only the saved places not in them', () => {
    const html = picker(others)
    const mine = html.slice(html.indexOf('data-testid="picker-my-towns"'), html.indexOf('data-testid="saved-places"'))
    expect([...mine.matchAll(/aria-pressed="(true|false)"/g)].map((m) => m[1])).toEqual(['false', 'false', 'true'])
    expect(mine.indexOf('Otherton, GA')).toBeLessThan(mine.indexOf('Testville, AL'))
    const saved = html.slice(html.indexOf('data-testid="saved-places"'))
    expect([saved.includes('Elsewhere, GA'), saved.includes('Otherton, GA')]).toEqual([true, false])
  })
  it('has no list for one town, and the saved places are whole', () => {
    const html = picker([])
    expect(html).not.toContain('picker-my-towns')
    expect(html.slice(html.indexOf('data-testid="saved-places"'))).toContain('Otherton, GA')
  })
})

describe('Make this my town', () => {
  it('is on the page of a town that isn’t the active one', () => {
    at.location = testville
    expect(draw(<MakeMyTown place={place} />)).toContain('Make this my town')
    at.location = null
    expect(draw(<MakeMyTown place={place} />)).toContain('data-testid="make-my-town"')
  })
  it('isn’t on the active town’s page, a state’s or a school district’s', () => {
    at.location = { state: 'GA', city: 'Otherton', county: '' }
    expect(draw(<MakeMyTown place={place} />)).toContain('Change town</button>')
    expect(draw(<MakeMyTown place={place} />)).not.toContain('Make this my town')
    at.location = null
    expect(draw(<MakeMyTown place={{ ...place, jurisdiction_type: 'state' }} />)).toContain('data-testid="change-town"')
    expect(draw(<MakeMyTown place={{ ...place, jurisdiction_type: 'school_district' }} />)).toContain('data-testid="change-town"')
  })
  it('stays while the account saves, then says how it went, and is back once another town is active', () => {
    const id = 'otherton_1300002'
    expect(makeMyTownView({ id, at: 'saving' }, id, true)).toBe('saving')
    expect(makeMyTownView({ id, at: 'kept' }, id, true)).toBe('kept')
    expect(makeMyTownView({ id, at: 'trouble' }, id, true)).toBe('trouble')
    expect(makeMyTownView({ id, at: 'kept' }, id, false)).toBe('button')
    expect(makeMyTownView({ id, at: 'kept' }, 'farside_2500003', false)).toBe('button')
    expect(makeMyTownView(null, id, true)).toBeNull()
  })
})
