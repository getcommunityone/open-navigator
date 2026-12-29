// #4251: Our Town Weekly with only an email address.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'

const auth = { isAuthenticated: false, isLoading: false, login: () => {} }
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => auth }))
const post = vi.fn()
vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })), post: (...a: unknown[]) => post(...a), delete: vi.fn() } }))

import { confirmNewsletter, subscribeByEmail } from '../api/newsletter'
import { confirmToken, NewsletterConfirmView } from '../pages/NewsletterConfirm'
import NewsletterSignup, { BriefSubscribed, ConfirmSubscribeView, SignupFormView, signupError, SubscribeButton, SubscribedView, type SignupFormViewProps } from './NewsletterSignup'

const noop = () => {}
const view = (o: Partial<SignupFormViewProps> = {}): SignupFormViewProps => ({
  id: 'x', placeName: 'Testville', jurisdictionId: 't_1', email: 'a@example.org', website: '', state: 'form', error: null,
  showEditionLink: true, quiet: false, onEmail: noop, onWebsite: noop, onSubmit: noop, onAgain: noop, ...o,
})
const draw = (ui: ReactElement, available?: boolean) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  if (available !== undefined) qc.setQueryData(['newsletter', 'status'], { available })
  return renderToStaticMarkup(<MemoryRouter><QueryClientProvider client={qc}>{ui}</QueryClientProvider></MemoryRouter>)
}
const signup = <NewsletterSignup jurisdictionId="t_1" placeName="Testville" />

afterEach(() => { auth.isAuthenticated = false; post.mockReset() })

describe('before the reader taps Subscribe', () => {
  it('asks nobody for an email address: one button, whoever they are and whatever the server can do', () => {
    for (const [signedIn, available] of [[false, true], [false, false], [true, true]] as const) {
      auth.isAuthenticated = signedIn
      const html = draw(signup, available)
      expect(html).not.toContain('type="email"')
      expect(html).toContain('aria-label="Subscribe to Our Town Weekly for Testville"')
      expect(html).not.toContain('Continue with')
    }
  })
})

describe('after a press on another button for the same email (#5542)', () => {
  const asked = <NewsletterSignup jurisdictionId="t_1" placeName="Testville" asked />

  it('opens at the next step, with no second Subscribe button', () => {
    expect(draw(asked, true)).toContain('type="email"')
    vi.stubGlobal('window', { location: { href: 'http://localhost/' } })
    expect(draw(asked, false)).toContain('data-testid="newsletter-sign-in"')
    vi.unstubAllGlobals()
    auth.isAuthenticated = true
    // Signed in, it still asks before it turns the email on.
    expect(draw(asked, true)).toContain('data-testid="newsletter-confirm"')
    expect(post).not.toHaveBeenCalled()
  })
})

describe('the button with its own words (the top of home, #5484)', () => {
  it('says them, for every reader, and still asks for no email address before the tap', () => {
    for (const [signedIn, available] of [[false, true], [false, false], [true, true]] as const) {
      auth.isAuthenticated = signedIn
      const html = draw(<NewsletterSignup jurisdictionId="t_1" placeName="Testville" buttonLabel="Get Testville’s weekly email" brief />, available)
      expect(html).toContain('>Get Testville’s weekly email</button>')
      // The name read aloud holds the words shown (WCAG 2.5.3).
      expect(html).toContain('aria-label="Get Testville’s weekly email"')
      expect(html).not.toContain('>Subscribe<')
      expect(html).not.toContain('type="email"')
    }
  })

  it('without them the button still says Subscribe', () => {
    const html = draw(<SubscribeButton placeName="Testville" onClick={noop} />)
    expect(html).toContain('>Subscribe</button>')
    expect(html).toContain('aria-label="Subscribe to Our Town Weekly for Testville"')
  })
})

describe('a reader who already gets the email, where one line is asked for (#5484)', () => {
  it('is told so in one sentence, with no switch', () => {
    const html = draw(<BriefSubscribed placeName="Testville" />)
    expect(html).toContain('You get Our Town Weekly for Testville by email on Mondays.')
    expect(html).toContain('role="status"')
    expect(html).not.toContain('<a ')
    expect(html).not.toContain('role="switch"')
  })

  it('a signed-in reader is sent to Settings to change it', () => {
    const html = draw(<BriefSubscribed placeName="Testville" settings />)
    expect(html).toContain('href="/settings?section=account&amp;tab=following"')
    expect(html).toContain('Change in Settings')
  })

  it('is told nothing will come when they have stopped all email', () => {
    const html = draw(<BriefSubscribed placeName="Testville" settings allOff />)
    expect(html).toContain('You stopped all email from us, so nothing will be sent.')
    expect(html).toContain('Turn it back on in Settings')
    expect(html).not.toContain('You get Our Town Weekly')
  })
})

describe('a signed-in reader', () => {
  it('confirms with no address field, told how often and how to stop', () => {
    const html = draw(<ConfirmSubscribeView placeName="Testville" email="a@example.org" busy={false} error={false} onConfirm={noop} onCancel={noop} />)
    expect(html).not.toContain('<input')
    expect(html).toContain('to a@example.org?')
    expect(html).toContain('One email a week, on Mondays')
    expect(html).toContain('turn it off')
    expect(html).not.toContain('subscribed')
  })
  it('a failed save says they are not subscribed', () => {
    const html = draw(<ConfirmSubscribeView placeName="Testville" busy={false} error onConfirm={noop} onCancel={noop} />)
    expect(html).toContain('you are not subscribed')
  })
  it('is told nothing will come when they have stopped all email', () => {
    expect(draw(<SubscribedView placeName="Testville" allOff={false} />)).toContain('You&#x27;re subscribed')
    const off = draw(<SubscribedView placeName="Testville" allOff />)
    expect(off).not.toContain('You&#x27;re subscribed')
    expect(off).toContain('nothing will be sent')
  })
})

describe('the form', () => {
  it('keeps the trap field away from people and screen readers', () => {
    const html = draw(<SignupFormView {...view()} />)
    expect(html).toMatch(/aria-hidden="true"[^>]*><label[^>]*>Leave this empty/)
    expect(html).toContain('tabindex="-1"')
  })
  it('takes the focus when a press opened it, and not when it stands on the page in a narrow box (#5566)', () => {
    const opened = draw(<SignupFormView {...view()} />), inPage = draw(<SignupFormView {...view({ inPage: true })} />)
    expect(opened).toMatch(/autofocus/i)
    expect(opened).toContain('sm:flex-row')
    expect(inPage).not.toMatch(/autofocus/i)
    expect(draw(<SignupFormView {...view({ inPage: true, takeFocus: true })} />)).toMatch(/autofocus/i)
    expect(inPage).not.toContain('sm:flex-row')
  })
  it('ties an error to the field and says what to do', () => {
    const html = draw(<SignupFormView {...view({ error: signupError({ response: { status: 422 } }) })} />)
    expect(html).toContain('role="alert"')
    expect(html).toContain('aria-invalid="true"')
    expect(signupError({ response: { status: 429 } })).toContain('wait an hour')
    expect(signupError(new Error('x'))).toContain('try again')
  })
  it('after sending, says to press the link, and nothing about whether the address is known', () => {
    const html = draw(<SignupFormView {...view({ state: 'sent' })} />)
    expect(html).toContain('Check your email')
    expect(html).toContain('If you already get it, nothing changes')
    expect(html).not.toContain('type="email"')
  })
  it('sends the address in the body, never in the address', async () => {
    post.mockResolvedValue({ data: {} })
    await subscribeByEmail({ email: 'a@example.org', jurisdictionId: 't_1', website: '' })
    expect(post.mock.calls[0]![0]).toBe('/newsletter/subscribe')
    expect(post.mock.calls[0]![1]).toMatchObject({ email: 'a@example.org', jurisdiction_id: 't_1' })
  })
})

describe('the confirmation page', () => {
  it('starts nothing by itself: it shows a button', () => {
    const html = draw(<NewsletterConfirmView state="ready" />)
    expect(html).toContain('Yes, send it to me')
    expect(post).not.toHaveBeenCalled()
  })
  it('reads the token from the link, then from the history entry', () => {
    expect(confirmToken(new URLSearchParams('token=abc'), null)).toBe('abc')
    expect(confirmToken(new URLSearchParams(), { newsletterToken: 'abc' })).toBe('abc')
    expect(confirmToken(new URLSearchParams(), null)).toBe('')
  })
  it('an expired link is an answer, not a failure; a server fault is a failure', async () => {
    post.mockRejectedValueOnce({ response: { status: 410 } })
    expect(await confirmNewsletter('x')).toBeNull()
    post.mockRejectedValueOnce({ response: { status: 503 } })
    await expect(confirmNewsletter('x')).rejects.toBeTruthy()
    expect(draw(<NewsletterConfirmView state="invalid" />)).toContain('expired or was already used')
  })
  it('names the town and links to its edition once done', () => {
    const html = draw(<NewsletterConfirmView state="done" result={{ status: 'subscribed', jurisdiction_id: 't_1', name: 'Testville' }} />)
    expect(html).toContain('Our Town Weekly · Testville comes every Monday.')
    expect(html).toContain('href="/this-week/t_1"')
  })
})
