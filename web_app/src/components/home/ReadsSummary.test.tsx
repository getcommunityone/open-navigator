import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import ReadsSummary from './ReadsSummary'

// #3275: the line over the map keeps two lines' height, so a short county line doesn't pull the map up under the pointer.
describe('ReadsSummary', () => {
  it('reserves two lines for a short line and a long one alike', () => {
    for (const text of ['Butler County: No meetings on data centers read here yet.', 'Morgan County: The public took no side on any question on data centers in the meetings we read here.']) {
      const html = renderToStaticMarkup(<ReadsSummary text={text} basis="How it is counted." />)
      expect(html).toContain('min-h-[2.75em]')
      expect(html).toContain('leading-snug')
      expect(html).toContain(text)
    }
  })
})
