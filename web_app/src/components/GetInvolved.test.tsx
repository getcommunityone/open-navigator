import { renderToStaticMarkup } from 'react-dom/server'
import { expect, it } from 'vitest'
import { CONTACT_EMAIL } from '../utils/contact'
import GetInvolved, { DEMOCRACYLAB_PROJECT_URL, GET_INVOLVED, GetInvolvedView } from './GetInvolved'

// #2069: three real ways to help; no placeholder links.
it('shows Get involved with an idea email, the DemocracyLab project and a donation email', () => {
  const html = renderToStaticMarkup(<GetInvolvedView canAsk />)
  expect(html).toContain('Get involved')
  expect(html).toContain(`mailto:${CONTACT_EMAIL}?subject=Idea`)
  expect(html).toContain(`mailto:${CONTACT_EMAIL}?subject=Donation`)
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

// #4339: we ask for gifts only where we may. A reader with no saved town, or one in another state, isn't asked.
it('leaves Donate out when the reader has no saved town in a state where we may ask', () => {
  const html = renderToStaticMarkup(<GetInvolved />)
  expect(html).not.toContain('Donat')
  expect(html).not.toContain('donat')
  expect(html).toContain('Volunteer on DemocracyLab')
})
