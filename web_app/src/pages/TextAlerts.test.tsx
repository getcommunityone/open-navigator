// #4290: the public text alerts page shows the real sign-up, and can't send anything.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { CONSENT_TEXT } from '../components/settings/TextAlertsPanel'
import routes from '../data/seo/routes.json'
import TextAlerts, { TEXT_ALERTS_TITLE } from './TextAlerts'

const html = renderToStaticMarkup(
  <MemoryRouter>
    <TextAlerts />
  </MemoryRouter>,
)
const inHtml = (s: string) => s.replace(/"/g, '&quot;').replace(/'/g, '&#x27;')

describe('Text alerts page (#4290)', () => {
  it('says what the texts are, how often, who sends them and how to stop', () => {
    expect(html).toContain(TEXT_ALERTS_TITLE)
    for (const words of ['plus a code each time you ask for one', '501(c)(3) nonprofit', 'We never text to raise money', 'Reply STOP to any text', 'HELP for help']) {
      expect(html).toContain(words)
    }
  })

  it('quotes the exact consent wording outside the pictures, with links to the terms and privacy policy', () => {
    const words = html.slice(html.indexOf('data-testid="text-consent-words"'))
    expect(words).toContain(inHtml(CONSENT_TEXT))
    expect(words).toContain('/legal/terms-of-service"')
    expect(words).toContain('/legal/privacy-policy"')
  })

  it('draws every step inert, so nothing on the page can take a number', () => {
    for (const mode of ['off', 'enter-number', 'enter-code', 'on']) {
      expect(html).toMatch(new RegExp(`<div inert="" data-testid="text-step-${mode}"`))
    }
    expect(html.match(/<form/g)).toHaveLength(2)
    expect(html.match(/inert=""/g)).toHaveLength(4)
  })

  it('uses each element id once', () => {
    const ids = [...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1])
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('has a title for crawlers and link previews, and stays out of the sitemap until texts are on', () => {
    const route = routes.routes.find((r) => r.path === '/text-alerts')
    expect(route?.title).toBe(TEXT_ALERTS_TITLE)
    expect(route?.sitemap).toBe(false)
  })
})
