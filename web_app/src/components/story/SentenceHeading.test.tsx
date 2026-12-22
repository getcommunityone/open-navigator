// #4773: the story SentenceHeading h2 holds only the plain sentence; interactive blank buttons and open option popups
// sit in a sibling container so options never leak into the heading's accessible name (#2206).
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SentenceHeading, { type BlankPart } from './SentenceHeading'

const metric: BlankPart = {
  id: 'metric',
  label: 'Metric',
  value: 'income',
  display: 'median household income',
  options: [
    { value: 'income', label: 'Median household income' },
    { value: 'rent', label: 'Median rent' },
  ],
  onChange: () => {},
}

describe('story SentenceHeading (#4773)', () => {
  it('keeps blank controls outside the h2 and preserves headingId on the h2', () => {
    const html = renderToStaticMarkup(<SentenceHeading headingId="matrix-top" parts={["What's the story with ", metric, '?']} />)
    const h2 = html.match(/<h2[^>]*>(.*?)<\/h2>/)
    expect(h2?.[0]).toContain('id="matrix-top"')
    expect(h2?.[0]).toContain('class="sr-only"')
    expect(h2?.[1]).toBe('What&#x27;s the story with median household income?')
    expect(h2?.[1]).not.toContain('Median rent')
    expect(html.indexOf('class="sh-blank-btn"')).toBeGreaterThan(html.indexOf('</h2>'))
    expect(html.indexOf('class="sh-title"')).toBeGreaterThan(html.indexOf('</h2>'))
  })
})
