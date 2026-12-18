import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import IsThisYou, { SpeakerClaimRequestForm } from './IsThisYou'
import { SideColumn, type Passage } from './SidesBlock'
import { EMPTY_SPEAKER_CLAIM_FORM } from '../../lib/speakerClaim'

// A signed-out reader on a site with every sign-in provider offered, so the "email before sign-in" order below is
// really checked.
vi.mock('../../hooks/useOfferedProviders', () => ({ useOfferedProviders: <T,>(list: readonly T[]) => [...list] }))
vi.mock('../../contexts/AuthContext', async (importOriginal) => ({
  ...(await importOriginal<typeof import('../../contexts/AuthContext')>()),
  useOptionalAuth: () => ({ isAuthenticated: false, login: () => {} }),
}))

// Test-only wording: nothing here is served by the app.
const p = (extra: Partial<Passage> = {}): Passage => ({ quote: 'quote', jurisdictionName: 'Testville', ...extra })
const noop = () => {}

describe('Is this you? (#1064)', () => {
  it('shows under a quote that carries a comment id, and only there', () => {
    expect(renderToStaticMarkup(<SideColumn title="For" items={[p({ commentId: 'pc-1' })]} />)).toContain('Is this you?')
    expect(renderToStaticMarkup(<SideColumn title="For" items={[p()]} />)).not.toContain('Is this you?')
    expect(renderToStaticMarkup(<SideColumn title="For" items={[p({ commentId: '' })]} />)).not.toContain('Is this you?')
  })

  it('starts closed: one button, no form', () => {
    const html = renderToStaticMarkup(<IsThisYou commentId="pc-1" />)
    expect(html).toContain('Is this you?')
    expect(html).not.toContain('<form')
  })

  it('lets a reader who is not signed in hide or remove by email, asks sign-in only to show or correct a name', () => {
    const html = renderToStaticMarkup(<IsThisYou commentId="pc-1" initialPhase="open" />)
    expect(html).toContain('data-testid="is-this-you-signin"')
    expect(html).toContain('hide your name or remove the quote without signing in')
    expect(html).toContain('To show your full name or correct it, sign in')
    expect(html).toContain('We don&#x27;t look you up or contact you.')
    expect(html).not.toContain('<form')
  })

  // Release review v1.0.0-rc.1: the email route to hide or remove needs no sign-in, and comes before any sign-in button.
  it('offers a hide-or-remove email naming the quote, before the sign-in buttons', () => {
    const html = renderToStaticMarkup(<IsThisYou commentId="pc-1" initialPhase="open" />)
    const mail = html.match(/href="(mailto:[^"]+)"[^>]*data-testid="is-this-you-email"|data-testid="is-this-you-email"[^>]*href="(mailto:[^"]+)"/)
    expect(mail).not.toBeNull()
    const href = (mail![1] ?? mail![2])!.replace(/&amp;/g, '&')
    expect(href).toContain(`subject=${encodeURIComponent('Hide my name or remove a quote')}`)
    expect(decodeURIComponent(href.split('body=')[1]!)).toContain('Quote: pc-1')
    const signIn = html.indexOf('Sign in with')
    expect(signIn).toBeGreaterThan(0)
    expect(html.indexOf('is-this-you-email')).toBeLessThan(signIn)
  })

  it('the signed-in form offers every request and asks claim for the meeting, the gist and a name', () => {
    const html = renderToStaticMarkup(<SpeakerClaimRequestForm commentId="pc-1" onSent={noop} onClose={noop} />)
    for (const label of ['Show my full name or organization', 'Correct who said it', 'Hide my name', 'Remove this quote', 'Send feedback']) {
      expect(html).toContain(label)
    }
    expect(html).toContain('I spoke at this meeting.')
    expect(html).toContain('The gist of what you said')
    expect(html).toContain('Full name or organization to show')
    expect(html).toContain('A moderator checks every request.')
  })

  it('hide asks for no name and no proof', () => {
    const html = renderToStaticMarkup(
      <SpeakerClaimRequestForm commentId="pc-1" onSent={noop} onClose={noop} initialForm={{ ...EMPTY_SPEAKER_CLAIM_FORM, action: 'hide' }} />,
    )
    expect(html).not.toContain('I spoke at this meeting.')
    expect(html).not.toContain('Full name or organization to show')
    expect(html).toContain('Anything else (optional)')
  })
})
