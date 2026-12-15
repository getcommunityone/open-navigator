import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SponsorsSection from './SponsorsSection'

describe('SponsorsSection (#3580)', () => {
  it('lists VidNavigator under Gold', () => {
    const html = renderToStaticMarkup(<SponsorsSection />)
    const gold = html.slice(html.indexOf('data-testid="sponsor-tier-gold"'))
    expect(html).toContain('id="sponsors"')
    expect(gold).toContain('>Gold<')
    expect(gold).toContain('href="https://vidnavigator.com"')
    expect(gold).toContain('>VidNavigator<')
  })

  it('hides tiers with no sponsors', () => {
    const html = renderToStaticMarkup(<SponsorsSection />)
    expect(html).not.toContain('sponsor-tier-silver')
    expect(html).not.toContain('sponsor-tier-bronze')
    expect(html).not.toContain('sponsor-tier-in_kind')
  })

  it('renders nothing when there are no sponsors', () => {
    expect(renderToStaticMarkup(<SponsorsSection sponsors={[]} />)).toBe('')
  })
})
