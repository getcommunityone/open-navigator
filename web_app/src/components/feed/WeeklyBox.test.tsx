// @vitest-environment node
// The weekly email beside the feed (#5566). Every place here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

const auth = { isAuthenticated: false, isLoading: false, login: () => {} }
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => auth }))
vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null, setLocation: () => Promise.resolve(true) }) }))
vi.mock('../../hooks/usePlacePick', () => ({ usePlacePick: () => () => {} }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })), post: vi.fn(), delete: vi.fn() } }))

import WeeklyBox from './WeeklyBox'

const town = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }
function draw(props: Partial<Parameters<typeof WeeklyBox>[0]>, available = true) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['newsletter', 'status'], { available })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}><MemoryRouter><WeeklyBox town={town} placeId={town.id} {...props} /></MemoryRouter></QueryClientProvider>,
  )
}

afterEach(() => { auth.isAuthenticated = false })

describe('the weekly email box', () => {
  it('asks for the town first, and for no email address until it knows one', () => {
    for (const available of [true, false]) {
      const html = draw({ town: null, placeId: undefined }, available)
      expect(html).toContain('Your town or ZIP code')
      expect(html).toMatch(/<button type="submit"[^>]*>Next<\/button>/)
      expect(html).not.toContain('type="email"')
      expect(html).not.toContain('Email address')
    }
  })

  it('then asks for the address, says how often it comes, and doesn’t take the focus of a page just opened', () => {
    const html = draw({})
    expect(html).toContain('Our Town Weekly · Testville')
    expect(html.split('One email a week, on Mondays').length - 1).toBe(1)
    expect(html).toContain('type="email"')
    expect(html).not.toMatch(/autofocus/i)
    // The button is under the field: the box is narrow.
    expect(html).not.toContain('sm:flex-row')
    expect(html).toContain('id="town"')
  })

  it('says in one line when sign-up by email isn’t open here, with no form that can’t work', () => {
    const html = draw({}, false)
    expect(html).toContain('data-testid="weekly-unavailable">Sign-up by email isn’t open yet.</p>')
    expect(html).toContain('>Sign in to get it</button>')
    expect(html).not.toContain('type="email"')
  })

  it('a signed-in reader has one button, and is asked for no address', () => {
    auth.isAuthenticated = true
    const html = draw({})
    expect(html).toContain('>Get weekly email</button>')
    expect(html).not.toContain('type="email"')
  })

  it('says so for a town we hold no record of, and holds its room while the record loads', () => {
    expect(draw({ placeId: undefined })).toContain('We don’t have a weekly email for Testville yet.')
    expect(draw({ placeId: undefined, pending: true })).not.toContain('We don’t have')
  })
})
