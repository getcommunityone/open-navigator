import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import RankStrip from './RankStrip'

describe('RankStrip (#2611)', () => {
  const strip = { bars: [1, 0.6, 0.3], at: 1, label: 'Alabama, #2', among: 'states' as const }

  it('draws no label over the highlighted bar (#2712: the card rank line says it), and the ends most and fewest', () => {
    const html = renderToStaticMarkup(<RankStrip strip={strip} />)
    expect(html).not.toContain('Alabama, #2')
    expect(html).not.toContain('data-rank-label')
    expect(html.indexOf('most')).toBeLessThan(html.indexOf('fewest'))
    expect(html).toContain('data-callout-strip=""')
  })

  it('has an "i" button named "How this is ranked" for one plain sentence, closed at first', () => {
    const html = renderToStaticMarkup(<RankStrip strip={strip} />)
    expect(html).toMatch(/<button[^>]*aria-label="How this is ranked"[^>]*>/)
    expect(html).toContain('aria-expanded="false"')
    expect(html).not.toContain('data-rank-note')
  })

  it('the note says what a bar is, what it measures and how many there are', () => {
    const html = renderToStaticMarkup(<RankStrip strip={strip} open />)
    expect(html).toContain('data-rank-note')
    expect(html).toContain('Each bar is a state')
    expect(html).toContain('meetings where the public took a side on the question shown')
    expect(html).toContain('3 states have one')
    expect(renderToStaticMarkup(<RankStrip strip={{ ...strip, among: 'counties' }} open />)).toContain('Each bar is a county')
  })

  it('no new colours: the highlighted bar is the rank ink, the rest the light grey', () => {
    const html = renderToStaticMarkup(<RankStrip strip={strip} />)
    expect(new Set([...html.matchAll(/fill="(#[0-9a-f]+)"/gi)].map((m) => m[1]!.toLowerCase()))).toEqual(new Set(['#292524', '#cbd5e1']))
  })
})
