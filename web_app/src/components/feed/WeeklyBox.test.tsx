// @vitest-environment node
// The weekly email beside the feed (#5566). Every place and address here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, describe, expect, it, vi } from 'vitest'

const auth = { isAuthenticated: false, isLoading: false, login: () => {}, user: null as { email: string } | null }
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => auth }))
vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })), post: vi.fn(), delete: vi.fn() } }))

import { followKeys } from '../../lib/follows'
import WeeklyBox, { WeeklySwitchView, type WeeklySwitchViewProps } from './WeeklyBox'

const town = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }
function draw(props: Partial<Parameters<typeof WeeklyBox>[0]> = {}, { available = true, on }: { available?: boolean; on?: boolean } = {}) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['newsletter', 'status'], { available })
  if (on !== undefined) qc.setQueryData(followKeys.notify('place', town.id), on)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}><MemoryRouter><WeeklyBox town={town} placeId={town.id} {...props} /></MemoryRouter></QueryClientProvider>,
  )
}
const buttons = (html: string) => [...html.matchAll(/<button[^>]*>([\s\S]*?)<\/button>/g)].map((m) => m[1]!.split(/<[^>]*>/).join(''))
const signIn = () => {
  auth.isAuthenticated = true
  auth.user = { email: 'reader@example.org' }
}

afterEach(() => {
  auth.isAuthenticated = false
  auth.user = null
})

describe('the weekly email beside the feed', () => {
  it('with no town known is one button that opens the town picker, and asks for no address', () => {
    for (const available of [true, false]) {
      const html = draw({ town: null, placeId: undefined }, { available })
      expect(buttons(html)).toEqual(['Get weekly email'])
      expect(html).toContain('Choose your town first.')
      expect(html).not.toContain('<input')
    }
  })

  it('signed out is one button too: the address is asked for only once it is pressed', () => {
    const html = draw()
    expect(html).toContain('Our Town Weekly · Testville')
    expect(html).toContain('<strong>Free.</strong> One email a week, on Mondays')
    expect(buttons(html)).toEqual(['Get weekly email'])
    expect(html).not.toContain('<input')
    expect(html).toContain('id="town"')
  })

  it('opens at the address for a reader who pressed the button before they had a town', () => {
    const html = draw({ asked: true })
    expect(html).toContain('type="email"')
    // The box is narrow: the form's button is under its field.
    expect(html).not.toContain('sm:flex-row')
  })

  it('says in one line when sign-up by email isn’t open here, with no form that can’t work', () => {
    for (const asked of [false, true]) {
      const html = draw({ asked }, { available: false })
      expect(html).toContain('data-testid="weekly-unavailable">Sign-up by email isn’t open yet.</p>')
      expect(buttons(html)).toEqual(['Sign in to get it'])
      expect(html).not.toContain('<input')
    }
  })

  it('signed in says on or off and the address it goes to, with one button to change it', () => {
    signIn()
    const off = draw({}, { on: false })
    expect(off.split(/<[^>]*>/).join('')).toContain('Off. Turn it on and it goes to reader@example.org. You’ll also follow Testville.')
    expect(buttons(off)).toEqual(['Turn on'])
    const on = draw({}, { on: true })
    expect(on.split(/<[^>]*>/).join('')).toContain('On. It goes to reader@example.org.')
    expect(buttons(on)).toEqual(['Turn off'])
    expect(off + on).not.toContain('<input')
  })

  it('never guesses the setting: nothing is said while it is read', () => {
    signIn()
    const html = draw()
    expect(buttons(html)).toEqual([])
    expect(html).not.toContain('weekly-state')
  })

  it('says so for a town we hold no record of, and holds its room while the record loads', () => {
    expect(draw({ placeId: undefined })).toContain('We don’t have a weekly email for Testville yet.')
    expect(draw({ placeId: undefined, pending: true })).not.toContain('We don’t have')
  })
})

describe('the switch', () => {
  const view = (over: Partial<WeeklySwitchViewProps> = {}) =>
    renderToStaticMarkup(<MemoryRouter><WeeklySwitchView townName="Testville" email="reader@example.org" on={false} allOff={false} followed busy={false} error={false} onSet={() => {}} {...over} /></MemoryRouter>)

  it('doesn’t repeat that it follows a town the reader follows', () => {
    expect(view()).not.toContain('also follow')
  })
  it('names the town in what is read aloud, beside the words shown', () => {
    expect(view()).toContain('aria-label="Turn on the weekly email for Testville"')
  })
  it('keeps a keyboard reader’s place while it saves: the button is never taken away', () => {
    const html = view({ busy: true })
    expect(html).toContain('aria-disabled="true"')
    expect(html).not.toMatch(/<button[^>]* disabled/)
  })
  it('says when a press didn’t go through, and that all email is stopped', () => {
    expect(view({ error: true })).toContain('role="alert"')
    const stopped = view({ allOff: true, on: true })
    expect(stopped).toContain('You stopped all email from us, so nothing is sent.')
    expect(buttons(stopped)).toEqual([])
  })
  it('has words where the account has no address on file here', () => {
    expect(view({ email: null })).toContain('your account’s email address')
  })
})
