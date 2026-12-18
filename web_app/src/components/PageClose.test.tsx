import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8')
const footer = readFileSync(new URL('./SiteFooter.tsx', import.meta.url), 'utf8')
const layout = readFileSync(new URL('./Layout.tsx', import.meta.url), 'utf8')

describe('the floating Close never covers the footer (#4568)', () => {
  it('the footer carries the mark the rule looks for', () => {
    expect(footer).toMatch(/<footer\s+data-site-footer/)
  })
  it('Close sits in main and the footer follows it, as the rule expects', () => {
    expect(layout).toMatch(/<main[^>]*>[\s\S]*<PageClose \/>[\s\S]*<\/main>\s*<SiteFooter \/>/)
  })
  it('a page with Close ends its footer with room for it (Close is 44px, 16px up)', () => {
    expect(css).toMatch(/main:has\(\[data-testid='page-close-row'\]\) ~ \[data-site-footer\] \{\s*padding-bottom: 72px;/)
  })
})
