import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { CONTACT_EMAIL } from '../utils/contact'
import { PAYPAL_DONATE_URL, ZEFFY_FORM_URL } from './actions/DollarAsk'
import GetInvolved, { DEMOCRACYLAB_PROJECT_URL, DONATE_PAYPAL_LINE, GET_INVOLVED, GetInvolvedView, VOLUNTEER_DOCS_URL } from './GetInvolved'

// #2069: three real ways to help; no placeholder links.
it('shows Get involved with an idea email, the DemocracyLab project and two ways to donate', () => {
  const html = renderToStaticMarkup(<GetInvolvedView canAsk />)
  expect(html).toContain('Get involved')
  expect(html).toContain(`mailto:${CONTACT_EMAIL}?subject=Idea`)
  expect(html).toContain(`href="${ZEFFY_FORM_URL}"`)
  expect(html).toContain(`href="${PAYPAL_DONATE_URL}"`)
  expect(html).not.toContain('subject=Donation')
  expect(html).toContain(`href="${DEMOCRACYLAB_PROJECT_URL}"`)
  expect(DEMOCRACYLAB_PROJECT_URL).toBe('https://www.democracylab.org/projects/1951')
})

it('opens the external DemocracyLab link safely in a new tab', () => {
  const html = renderToStaticMarkup(<GetInvolved />)
  expect(html).toMatch(/href="https:\/\/www\.democracylab\.org\/projects\/1951"[^>]*target="_blank"[^>]*rel="noopener noreferrer"/)
})

it('has no placeholder links', () => {
  for (const item of GET_INVOLVED) {
    expect(item.href).not.toMatch(/^#$|example\.com|placeholder|TODO/i)
  }
})

// #4339, #5572, #5625: our own form shows only where we may ask. PayPal is offered everywhere, a reader with no town included.
it('offers PayPal alone where we may not ask, and never an email to give', () => {
  for (const html of [renderToStaticMarkup(<GetInvolved />), renderToStaticMarkup(<GetInvolvedView canAsk={false} />)]) {
    expect(html).toContain('Donate</h3>')
    expect(html).toContain(DONATE_PAYPAL_LINE)
    expect(html).toContain(`href="${PAYPAL_DONATE_URL}"`)
    expect(html).not.toContain(ZEFFY_FORM_URL)
    expect(html).not.toContain('subject=Donation')
  }
})

it('links how volunteering works next to the DemocracyLab link', () => {
  const html = renderToStaticMarkup(<GetInvolvedView canAsk={false} />)
  expect(VOLUNTEER_DOCS_URL).toMatch(/\/volunteers$/)
  expect(html).toContain(`href="${VOLUNTEER_DOCS_URL}"`)
  expect(html).toContain('How volunteering works')
  expect(html).toMatch(/href="https:\/\/www\.democracylab\.org\/projects\/1951"[^>]*target="_blank"[^>]*rel="noopener noreferrer"/)
})
