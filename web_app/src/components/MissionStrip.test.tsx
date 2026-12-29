import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import MissionStrip, { TAG_LINE } from './MissionStrip'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')
const html = renderToStaticMarkup(
  <MemoryRouter>
    <MissionStrip />
  </MemoryRouter>,
)

describe('the nonprofit line under the header (#5516)', () => {
  it('says the owner’s words, unchanged, the same as the footer', () => {
    expect(TAG_LINE).toBe('A nonprofit, nonpartisan navigator for your local government.')
    expect(html).toContain(`>${TAG_LINE}</p>`)
    expect(read('./SiteFooter.tsx')).toContain(TAG_LINE)
  })

  it('links to our mission, where the footer’s link goes, in the same tab', () => {
    expect(html).toMatch(/<a[^>]*data-testid="mission-strip-link"[^>]*href="\/about#impact"|<a[^>]*href="\/about#impact"[^>]*data-testid="mission-strip-link"/)
    expect(html).toMatch(/>Our mission <span aria-hidden="true">→<\/span><\/a>/)
    expect(html).not.toContain('target="_blank"')
    expect(read('./SiteFooter.tsx')).toMatch(/to="\/about#impact"[\s\S]{0,400}Our mission/)
  })

  it('is a pale strip with dark teal words, and the link is a 44 px target', () => {
    const strip = /<section aria-label="Who runs this site" data-testid="mission-strip" class="([^"]*)"/.exec(html)![1]
    expect(strip).toContain('bg-[#f0fdfa]')
    expect(strip).toContain('text-[#115e59]')
    const link = /<a[^>]*class="([^"]*)"[^>]*>Our mission/.exec(html)![1]
    expect(link).toContain('min-h-11')
    expect(link).toContain('whitespace-nowrap')
    expect(link).toContain('focus-visible:outline-2')
  })

  it('hides nothing at any width: the words wrap beside the link on a narrow phone', () => {
    const classes = Array.from(html.matchAll(/class="([^"]*)"/g)).flatMap((m) => m[1]!.split(' '))
    expect(classes.filter((c) => /(^|:)(hidden|invisible|sr-only)$/.test(c))).toEqual([])
  })

  it('sits on Home right under the header, outside it, so it scrolls away and the header alone stays', () => {
    const home = read('../pages/HomeV9.tsx')
    // A signed-in reader whose Home opens on their own feed (#5532) has read the line already: the feed comes first there.
    expect(home).toMatch(/<SiteHeader \/>\s*\{!feedFirst && <MissionStrip \/>\}/)
    const header = read('./SiteHeader.tsx')
    expect(header).not.toContain('sh-tagline')
    expect(header).not.toContain('<MissionStrip')
    expect(header).not.toContain('header-mission-link')
  })
})
