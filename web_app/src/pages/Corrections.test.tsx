import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import routes from '../data/seo/routes.json'
import Corrections, { CORRECTIONS_TITLE } from './Corrections'

const html = renderToStaticMarkup(
  <MemoryRouter>
    <Corrections />
  </MemoryRouter>,
)

describe('Corrections and removals page (#1064)', () => {
  it('names every request a speaker can make from a quote', () => {
    expect(html).toContain(CORRECTIONS_TITLE)
    expect(html).toContain('Is this you?')
    for (const ask of ['show your full name or organization', 'correct who said it', 'hide your name', 'remove the quote', 'feedback']) {
      expect(html).toContain(ask)
    }
  })

  it('says hide and remove need no proof, and a person reviews every request', () => {
    expect(html).toContain('you don&#x27;t need to prove anything')
    expect(html).toContain('A person reviews every request by hand')
    expect(html).toContain('Once a hide or remove is approved, it shows the next time the page loads.')
    expect(html).toContain('honour a removal request even without full proof')
  })

  it('promises no lookup and no contact', () => {
    expect(html).toContain('we never look up anything else about you')
    expect(html).toContain('We never email, text or call you unless you ask us to.')
  })

  it('is a public route in the sitemap', () => {
    const list = (routes as { routes?: { path: string; sitemap?: boolean }[] }).routes ?? (routes as unknown as { path: string; sitemap?: boolean }[])
    expect(list.find((r) => r.path === '/corrections')?.sitemap).toBe(true)
  })
})
