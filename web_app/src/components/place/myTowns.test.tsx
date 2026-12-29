// @vitest-environment node
// Every place and person here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { FollowItem } from '../../lib/follows'
import { followKeys } from '../../lib/follows'
import { useMyTowns } from '../../hooks/useMyTowns'
import MakeMyTown from './MakeMyTown'
import { MyTownsRowView } from './MyTownsRow'

const at = vi.hoisted(() => ({ signedIn: false, user: null as object | null, location: null as object | null, fetchPlace: vi.fn(async () => null) }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => ({ user: at.user, isAuthenticated: at.signedIn, isLoading: false }) }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: at.location, setLocation: vi.fn() }) }))
vi.mock('../../api/places', () => ({ fetchPlace: at.fetchPlace }))

const place = { jurisdiction_id: 'otherton_1300002', jurisdiction_type: 'city', name: 'Otherton', state_code: 'GA', state: 'Georgia', shares_city_name: false }
const follow = (target_id: string, label: string): FollowItem => ({ target_type: 'place', target_id, label, url: null, created_at: null, notify: true })
function draw(node: React.ReactNode, follows: FollowItem[] = []) {
  const qc = new QueryClient()
  qc.setQueryData(followKeys.list(), follows)
  const html = renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider>)
  return { html }
}
const Names = () => <p>{useMyTowns().towns.map((t) => `${t.name}${t.active ? '*' : ''}`).join(' | ')}</p>

beforeEach(() => {
  Object.assign(at, { signedIn: false, user: null, location: null })
})

describe('the row of the reader’s towns (#5524)', () => {
  const towns = [{ id: 'a_0100001', name: 'Testville, AL', active: true }, { id: 'b_1300002', name: 'Otherton, GA', active: false }]
  const row = (t: typeof towns) => draw(<MyTownsRowView towns={t} hrefOf={(id) => `/jurisdiction/${id}/meetings`} onSwitch={() => {}} />).html
  it('links each town’s same tab, says which is active, and is 44 pixels high', () => {
    const html = row(towns)
    expect(html).toContain('href="/jurisdiction/b_1300002/meetings"')
    expect(html.match(/aria-current="true"/g)).toHaveLength(1)
    expect(html.slice(html.indexOf('aria-current="true"'), html.indexOf('b_1300002'))).toContain('Testville, AL')
    expect(html.match(/min-h-\[44px\]/g)).toHaveLength(2)
  })
  it('isn’t there for one town', () => {
    expect(row(towns.slice(0, 1))).toBe('')
  })
})

describe('which towns are the reader’s', () => {
  it('signed out it is the one town, and nothing is asked', () => {
    at.location = { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_0100001' }
    expect(draw(<Names />, [follow('otherton_1300002', 'Otherton')]).html).toBe('<p>Testville, AL*</p>')
    expect(at.fetchPlace).not.toHaveBeenCalled()
  })
  it('signed in it adds the account’s town and the places followed', () => {
    Object.assign(at, { signedIn: true, user: { state: 'AL', city: 'Testville' }, location: { state: 'AL', city: 'Testville', county: '', jurisdiction_id: 'testville_0100001' } })
    expect(draw(<Names />, [follow('otherton_1300002', 'Otherton')]).html).toBe('<p>Testville, AL* | Otherton, GA</p>')
  })
})

describe('Make this my town', () => {
  it('is on the page of a town that isn’t the active one', () => {
    at.location = { state: 'AL', city: 'Testville', county: '' }
    expect(draw(<MakeMyTown place={place} />).html).toContain('Make this my town')
    at.location = null
    expect(draw(<MakeMyTown place={place} />).html).toContain('data-testid="make-my-town"')
  })
  it('isn’t on the active town’s page, a state’s or a school district’s', () => {
    at.location = { state: 'GA', city: 'Otherton', county: '' }
    expect(draw(<MakeMyTown place={place} />).html).toBe('')
    at.location = null
    expect(draw(<MakeMyTown place={{ ...place, jurisdiction_type: 'state' }} />).html).toBe('')
    expect(draw(<MakeMyTown place={{ ...place, jurisdiction_type: 'school_district' }} />).html).toBe('')
  })
})
