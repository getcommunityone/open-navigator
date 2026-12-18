// #3783: Settings → Following text alerts. Static renders of each state, the mode rule and the error wording.
// Test-only states: no number or code here is real, and nothing is sent.
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { HOW_TO_STOP, TextAlertsView, WHAT_YOU_GET, textPanelMode, type TextMode } from './TextAlertsPanel'
import { phoneErrorMessage, TEXT_CONSENT_VERSION, type PhoneState } from '../../lib/phone'

const state = (p: Partial<PhoneState>): PhoneState => ({ has_phone: false, confirmed: false, last_digits: null, can_text: true, ...p })
const noop = () => {}
const render = (mode: TextMode, lastDigits: string | null = null, error: string | null = null, canText = true) =>
  renderToStaticMarkup(
    <TextAlertsView
      mode={mode}
      lastDigits={lastDigits}
      canText={canText}
      busy={false}
      error={error}
      onTurnOn={noop}
      onTurnOff={noop}
      onSendNumber={noop}
      onConfirm={noop}
      onNewCode={noop}
      onCancel={noop}
    />,
  )
const plain = (s: string) => s.replace(/"/g, '&quot;')

describe('textPanelMode', () => {
  it('shows nothing until the server answers', () => {
    expect(textPanelMode(undefined, 'idle')).toBe('hidden')
    expect(textPanelMode(null, 'number')).toBe('hidden')
  })

  it('stays hidden while the API cannot really text and the reader has no number', () => {
    expect(textPanelMode(state({ can_text: false }), 'idle')).toBe('hidden')
    expect(textPanelMode(state({ can_text: false }), 'number')).toBe('hidden')
  })

  it('is off by default, and asks for a number only after the reader turns it on', () => {
    expect(textPanelMode(state({}), 'idle')).toBe('off')
    expect(textPanelMode(state({}), 'number')).toBe('enter-number')
  })

  it('asks for the code while the number is unconfirmed', () => {
    expect(textPanelMode(state({ has_phone: true, last_digits: '00' }), 'idle')).toBe('enter-code')
    expect(textPanelMode(state({ has_phone: true, last_digits: '00' }), 'code')).toBe('enter-code')
    expect(textPanelMode(state({ has_phone: true }), 'number')).toBe('enter-number')
  })

  it('is on only once the number is confirmed, even if texting is switched off on the server', () => {
    expect(textPanelMode(state({ has_phone: true, confirmed: true }), 'idle')).toBe('on')
    expect(textPanelMode(state({ has_phone: true, confirmed: true, can_text: false }), 'idle')).toBe('on')
  })
})

describe('TextAlertsView', () => {
  it('renders nothing when hidden', () => {
    expect(render('hidden')).toBe('')
  })

  it('off: a switch that is off, what the reader will get and how to stop, and no number field yet', () => {
    const html = render('off')
    expect(html).toContain('role="switch"')
    expect(html).toContain('aria-checked="false"')
    expect(html).toContain(plain(WHAT_YOU_GET))
    expect(html).toContain(HOW_TO_STOP)
    expect(html).not.toContain('type="tel"')
  })

  it('enter-number: the consent wording sits right above the button that agrees to it', () => {
    const html = render('enter-number')
    expect(html).toContain('type="tel"')
    expect(html).toContain('data-testid="text-alerts-consent"')
    expect(html).toContain('Message and data rates may apply')
    expect(html).toContain('Agree and text me a code')
    expect(html.indexOf('text-alerts-consent')).toBeLessThan(html.indexOf('Agree and text me a code'))
  })

  it('enter-number: the consent says what, how often, the cost and how to stop, and links the terms and policy (#4290)', () => {
    const html = render('enter-number')
    const consent = html.slice(html.indexOf('data-testid="text-alerts-consent"'), html.indexOf('type="submit"'))
    for (const words of ['public meetings and hearings', 'up to one alert a day', 'not a condition', 'Message and data rates may apply', 'Reply STOP', 'HELP']) {
      expect(consent).toContain(words)
    }
    expect(consent).toContain('/legal/terms-of-service"')
    expect(consent).toContain('/legal/privacy-policy"')
  })

  it('enter-code: names only the last two digits and says nothing is texted before confirming', () => {
    const html = render('enter-code', '00')
    expect(html).toContain('Enter the 6-digit code we texted to the number ending 00')
    expect(html).toContain('one-time-code')
    expect(html).toContain('No alert is texted until the number is confirmed.')
    expect(html).toContain('Remove this number')
    expect(html).not.toContain('role="switch"')
  })

  it('enter-code: no "Send a new code" while the API cannot text', () => {
    expect(render('enter-code', '00')).toContain('Send a new code')
    const html = render('enter-code', '00', null, false)
    expect(html).not.toContain('Send a new code')
    expect(html).toContain('Remove this number')
  })

  it('on: the switch is on and says where texts go', () => {
    const html = render('on', '42')
    expect(html).toContain('aria-checked="true"')
    expect(html).toContain('Texts go to the number ending 42.')
  })

  it('shows an error as an alert', () => {
    expect(render('enter-code', '00', "That code didn't match. 4 tries left.")).toContain('role="alert"')
  })
})

describe('phoneErrorMessage', () => {
  const err = (status: number, data: Record<string, unknown> = {}) => ({ response: { status, data } })
  it('says what went wrong in plain words, never quoting the number', () => {
    expect(phoneErrorMessage(err(422), 'number')).toContain('US mobile number')
    expect(phoneErrorMessage(err(409), 'number')).toBe('That number is already used by another account.')
    expect(phoneErrorMessage(err(429, { detail: 'Too many codes today. Try again tomorrow.' }), 'number')).toBe(
      'Too many codes today. Try again tomorrow.',
    )
    expect(phoneErrorMessage(err(502), 'number')).toBe("We couldn't send the text. Please try again.")
    expect(phoneErrorMessage(err(400, { attempts_left: 1 }), 'code')).toBe("That code didn't match. 1 try left.")
    expect(phoneErrorMessage(err(400, { attempts_left: 3 }), 'code')).toBe("That code didn't match. 3 tries left.")
    expect(phoneErrorMessage(err(410), 'code')).toBe('That code has expired. Ask for a new one.')
    expect(phoneErrorMessage(new Error('offline'), 'remove')).toBe("That didn't save. Please try again.")
  })

  it('has a consent version the server accepts', () => {
    expect(TEXT_CONSENT_VERSION).toMatch(/^[A-Za-z0-9._-]{1,40}$/)
  })
})
