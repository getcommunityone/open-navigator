import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import HowCalculated, { HowCalculatedBody, howCalculatedLines, howCalculatedText } from './HowCalculated'

describe('HowCalculated', () => {
  it('prefers the method, else the whole basis, else nothing', () => {
    expect(howCalculatedText({ method: 'M.', basis: 'B1. B2.' })).toBe('M.')
    expect(howCalculatedText({ basis: 'B1. B2.' })).toBe('B1. B2.')
    expect(howCalculatedText({ basis: null })).toBeNull()
    expect(renderToStaticMarkup(<HowCalculated caption={{ basis: null }} />)).toBe('')
  })
  it('draws a closed "i" button with its aria wiring', () => {
    const html = renderToStaticMarkup(<HowCalculated caption={{ basis: 'B1. B2.' }} />)
    expect(html).toContain('aria-label="How this was calculated"')
    expect(html).toContain('aria-expanded="false"')
    expect(html).not.toContain('how-calculated-panel')
  })
  it('splits the explanation into one line per sentence (#3060)', () => {
    const basis =
      'The public was against data centers in 160 of 183 meetings where it spoke. The public spoke on data centers in 183 of 1,104 meetings read nationwide: 160 against data centers, 16 split and 7 for data centers. 6,874 of 7,978 aren\'t read yet. In 12 meetings, officials were for it and most public speakers against.'
    expect(howCalculatedLines({ basis })).toEqual([
      'The public was against data centers in 160 of 183 meetings where it spoke.',
      'The public spoke on data centers in 183 of 1,104 meetings read nationwide: 160 against data centers, 16 split and 7 for data centers.',
      "6,874 of 7,978 aren't read yet.",
      'In 12 meetings, officials were for it and most public speakers against.',
    ])
  })
  it('keeps abbreviations, initials and decimals inside their sentence', () => {
    expect(howCalculatedLines({ basis: 'St. Louis talks about it most. Then Ft. Worth, 1.5 per meeting. U.S. Rep. John Q. Public spoke.' })).toEqual([
      'St. Louis talks about it most.',
      'Then Ft. Worth, 1.5 per meeting.',
      'U.S. Rep. John Q. Public spoke.',
    ])
    expect(howCalculatedLines({ method: 'One line only.', basis: 'B1. B2.' })).toEqual(['One line only.'])
    expect(howCalculatedLines({ basis: null })).toEqual([])
  })
  it('draws several sentences as bullets and one sentence as plain text', () => {
    const list = renderToStaticMarkup(<HowCalculatedBody lines={['A one.', 'B two.']} />)
    expect(list).toBe('<ul class="how-calculated-list"><li>A one.</li><li>B two.</li></ul>')
    expect(renderToStaticMarkup(<HowCalculatedBody lines={['Only.']} />)).toBe('<span class="how-calculated-line">Only.</span>')
  })
})
