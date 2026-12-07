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
})
