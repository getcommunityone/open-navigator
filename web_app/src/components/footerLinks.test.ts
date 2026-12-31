import { describe, expect, it } from 'vitest'
import routesData from '../data/seo/routes.json'
import { EXPLORE_LINKS } from './footerLinks'

describe('EXPLORE_LINKS', () => {
  it('links only public sitemap routes, each once', () => {
    const sitemap = new Set(routesData.routes.filter((r) => r.sitemap).map((r) => r.path))
    for (const link of EXPLORE_LINKS) {
      expect(sitemap.has(link.href), link.href).toBe(true)
      expect(link.label.trim()).not.toBe('')
    }
    expect(new Set(EXPLORE_LINKS.map((l) => l.href)).size).toBe(EXPLORE_LINKS.length)
  })

  it('has no How it works (owner, 2026-12-30, #5845)', () => {
    expect(EXPLORE_LINKS.some((l) => l.href.startsWith('/how-it-works'))).toBe(false)
  })

  it('leads to the Meetings page (#5596)', () => {
    expect(EXPLORE_LINKS).toContainEqual({ label: 'Meetings', href: '/meetings' })
  })

  it('folds Topics into Data stories (owner, 2026-12-18, #4588)', () => {
    const hrefs = EXPLORE_LINKS.map((l) => l.href)
    expect(hrefs).toContain('/stories')
    expect(hrefs).not.toContain('/browse-topics')
  })
})
