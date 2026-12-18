import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import CompareMenu from './CompareMenu'

// #2038: the Compare menu as markup.
const html = (compare: 'all' | 'public' | 'officials' | 'divergence' | 'survey', neutral: 'exclude' | 'include' = 'exclude', extra: { survey?: boolean; descriptive?: boolean } = {}) =>
  renderToStaticMarkup(<CompareMenu choice={{ compare, neutral }} onChange={() => {}} {...extra} />)
const opts = (h: string) => [...h.matchAll(/<option[^>]*>([^<]*)<\/option>/g)].map((m) => m[1])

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
      expect(h).toContain('<span>Leave no-side places grey</span>')
      expect(h).not.toContain('Exclude neutral')
      expect(html(c, 'include')).not.toMatch(/<input[^>]*checked/)
    }
  })
  // #3112
  it('has no Survey option unless the topic has a survey measure', () => {
    expect(opts(html('public'))).not.toContain('Survey')
    expect(opts(html('public', 'exclude', { survey: true }))).toEqual(['All comments', 'Public comments', 'Voting officials', 'Public vs. Voting Officials (Divergence)', 'Survey'])
  })
  it('a descriptive topic with a survey gets Meetings and Survey, and no neutral box', () => {
    const h = html('public', 'exclude', { survey: true, descriptive: true })
    expect(opts(h)).toEqual(['Meetings', 'Survey'])
    expect(h).not.toContain('compare-neutral')
    expect(html('survey', 'exclude', { survey: true, descriptive: true })).toMatch(/<option[^>]*value="survey"[^>]*selected|<option[^>]*selected[^>]*value="survey"/)
  })
  it('hides the neutral box while Survey is chosen on a v4 topic, and shows it otherwise', () => {
    expect(html('survey', 'exclude', { survey: true })).not.toContain('compare-neutral')
    expect(html('public', 'exclude', { survey: true })).toContain('compare-neutral')
  })
})
