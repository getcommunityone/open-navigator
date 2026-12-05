import { describe, expect, it } from 'vitest'
import { splitBasis } from './basisLead'

// The owner, 2026-12-04: "I don't think most humans will read this wall of numbers." One sentence shows; the rest waits
// behind "How we counted".
describe('splitBasis', () => {
  it('keeps the first sentence and puts the rest away', () => {
    const b = splitBasis('Most meetings were against data centers: 6 of 8 where the public spoke. Of 71 meetings read so far (of 98 where it came up) in Alabama, the public spoke in 8. In 63 it didn\'t speak on it.')
    expect(b.lead).toBe('Most meetings were against data centers: 6 of 8 where the public spoke.')
    expect(b.rest).toBe('Of 71 meetings read so far (of 98 where it came up) in Alabama, the public spoke in 8. In 63 it didn\'t speak on it.')
  })
  it('does not cut inside a number or an abbreviation', () => {
    expect(splitBasis('U.S. officials sided against the public in 23 meetings. More text.').lead).toBe('U.S. officials sided against the public in 23 meetings.')
    expect(splitBasis('It rose 2.5 times. Then fell.').lead).toBe('It rose 2.5 times.')
  })
  it('is the whole text with one sentence, and empty for none', () => {
    expect(splitBasis('Only one.')).toEqual({ lead: 'Only one.', rest: '' })
    expect(splitBasis(null)).toEqual({ lead: '', rest: '' })
  })
})
