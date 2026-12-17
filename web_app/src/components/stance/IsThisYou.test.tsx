import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import IsThisYou, { SpeakerClaimRequestForm } from './IsThisYou'
import { SideColumn, type Passage } from './SidesBlock'
import { EMPTY_SPEAKER_CLAIM_FORM } from '../../lib/speakerClaim'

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

  it('asks a reader who is not signed in to sign in first, and promises no lookup or contact', () => {
    const html = renderToStaticMarkup(<IsThisYou commentId="pc-1" initialPhase="open" />)
    expect(html).toContain('data-testid="is-this-you-signin"')
    expect(html).toContain('Sign in first')
    expect(html).toContain('We don&#x27;t look you up or contact you.')
    expect(html).not.toContain('<form')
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
