import { describe, expect, it } from 'vitest'
import { cleanSnippet, transcriptNoise, humanDate, isWeakMatch, stripTitleDate } from './data'

describe('muse wonder helpers', () => {
  it('formats human dates', () => {
    expect(humanDate('2026-10-13')).toBe('Oct 13, 2026')
    expect(humanDate(null)).toBeNull()
  })
  it('strips a repeated date from a meeting title', () => {
    expect(stripTitleDate('December 7, 2026 Board of Supervisors Meeting')).toBe('Board of Supervisors meeting')
    expect(stripTitleDate('City of Vineland Council Meeting: December 8, 2026')).toBe('City of Vineland Council meeting')
    expect(stripTitleDate('12/14/2026 City Council Work Session')).toBe('City Council Work Session')
    expect(stripTitleDate('Data center zoning ordinance (tentative)')).toBe('Data center zoning ordinance (tentative)')
  })
  it('treats a proper-name match as weak and a topic match as strong', () => {
    expect(isWeakMatch('approval of permits for <mark>Flock</mark> <mark>Safety</mark> infrastructure.')).toBe(true)
    expect(isWeakMatch('The commission opened nominations for the <mark>Healthcare</mark> Authority to replace Neil B.')).toBe(true)
    expect(isWeakMatch('<mark>Property</mark> <mark>tax</mark> assessment appeal for DRP <mark>Properties</mark>.')).toBe(false)
    expect(isWeakMatch('rescind our <mark>data</mark> <mark>center</mark> moratorium.')).toBe(false)
    expect(isWeakMatch('We oppose the <mark>Flock</mark> cameras on Main Street.')).toBe(false)
    expect(isWeakMatch('This authorizes a rideway permit to <mark>flock</mark> <mark>safety</mark>.')).toBe(true)
    expect(isWeakMatch('Permit to <mark>flock</mark> <mark>safety</mark> for <mark>Flock</mark> cameras downtown.')).toBe(false)
  })
  it('drops a doubled closing quote and marks a cut-off quote', () => {
    expect(cleanSnippet('We heard about the <mark>data</mark> <mark>center</mark> last week.”')).toBe('We heard about the <mark>data</mark> <mark>center</mark> last week.')
    expect(cleanSnippet('The <mark>data</mark> <mark>center</mark> board asked for more time and also')).toBe('The <mark>data</mark> <mark>center</mark> board asked for more time and also…')
  })
  it('scores garbled transcript lines as noisy', () => {
    expect(transcriptNoise('A lot of people has gone kind of marry this with the flock cameras.')).toBeGreaterThan(0)
    expect(transcriptNoise('U next items six is staff reports andformational briefings report.')).toBeGreaterThan(0)
    expect(transcriptNoise('of the the data centers')).toBeGreaterThan(0)
    expect(transcriptNoise('I have a motion for a resolution that we rescind our data center moratorium.')).toBe(0)
  })
})
