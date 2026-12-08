import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import CompareMenu from './CompareMenu'

// #2038: the Compare menu as markup.
const html = (compare: 'all' | 'public' | 'officials' | 'divergence', neutral: 'exclude' | 'include' = 'exclude') =>
  renderToStaticMarkup(<CompareMenu choice={{ compare, neutral }} onChange={() => {}} />)

describe('CompareMenu', () => {
  it('is a labelled select with the four options in the owner’s order', () => {
    const h = html('all')
    expect(h).toContain('Compare:')
    expect(h).toMatch(/<label[^>]*for="[^"]+-compare"/)
    const opts = [...h.matchAll(/<option[^>]*>([^<]*)<\/option>/g)].map((m) => m[1])
    expect(opts).toEqual(['All comments', 'Public comments', 'Voting officials', 'Public vs. Voting Officials (Divergence)'])
  })
  it('the neutral box is enabled in every mode and ticked by default (#2042)', () => {
    for (const c of ['all', 'public', 'officials', 'divergence'] as const) {
      const h = html(c)
      expect(h).not.toMatch(/<input[^>]*disabled/)
      expect(h).toMatch(/<input[^>]*checked/)
      expect(h).toContain('Exclude neutral<span class="compare-neutral-aside"> (no side)</span>')
      expect(html(c, 'include')).not.toMatch(/<input[^>]*checked/)
    }
  })
})
