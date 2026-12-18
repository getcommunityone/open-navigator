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
import NewsletterSignup, { SignupFormView, signupError, type SignupFormViewProps } from './NewsletterSignup'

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

describe('who sees the form', () => {
  it('a signed-out reader gets one address field and one button', () => {
    const html = draw(signup, true)
    expect(html.match(/type="email"/g)).toHaveLength(1)
    expect(html.match(/type="submit"/g)).toHaveLength(1)
    expect(html).toContain('Get Our Town Weekly — Free')
    expect(html).toContain('No account required. Unsubscribe anytime.')
    expect(html).not.toContain('Sign in')
  })
  it('without real email on the server, the follow button stays and no form shows', () => {
    const html = draw(signup, false)
    expect(html).not.toContain('type="email"')
    expect(html).toContain('aria-label="Follow Testville"')
    expect(draw(<NewsletterSignup jurisdictionId="t_1" placeName="Testville" formOnly />, false)).toBe('')
  })
  it('a signed-in reader gets the one-press follow, not the form, named for the email it brings (release review 2026-12-18)', () => {
    auth.isAuthenticated = true
    const html = draw(signup, true)
    expect(html).not.toContain('type="email"')
    expect(html).toContain('<span>Get Our Town Weekly</span>')
    expect(html).toContain('aria-label="Get Our Town Weekly · Testville"')
  })
  it('signed out while the server cannot send email, the button stays "Follow": no email is promised', () => {
    const html = draw(signup, false)
    expect(html).toContain('<span>Follow</span>')
    expect(html).not.toContain('<span>Get Our Town Weekly</span>')
  })
})

describe('the form', () => {
  it('keeps the trap field away from people and screen readers', () => {
    const html = draw(<SignupFormView {...view()} />)
    expect(html).toMatch(/aria-hidden="true"[^>]*><label[^>]*>Leave this empty/)
    expect(html).toContain('tabindex="-1"')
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
