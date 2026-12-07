import { describe, expect, it } from 'vitest'
import { readablePlace, cleanSnippet, isUsStateOrDc, nationalAggregate, transcriptNoise, humanDate, isWeakMatch, stripTitleDate } from './data'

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

describe('nationalAggregate', () => {
  const mk = (n: number) => Object.fromEntries(Array.from({ length: 60 }, (_, i) => String(i + 1).padStart(2, '0')).filter((k) => isUsStateOrDc(k)).slice(0, n).map((k) => [k, { total_population: { '2024': 10 }, per_capita_income: { '2024': k === '01' ? 30 : 20 }, median_age: { '2024': 40 } }]))
  it('sums counts over the 50 states and DC only', () => {
    const by = { ...mk(51), '72': { total_population: { '2024': 1000 } } }
    expect(nationalAggregate(by, 'total_population', 'count', '2024')).toEqual({ value: 510, method: 'sum' })
  })
  it('weights per-capita income by population', () => {
    expect(nationalAggregate(mk(51), 'per_capita_income', 'currency', '2024')!.value).toBeCloseTo((30 + 50 * 20) / 51)
  })
  it('gives no figure for a median, a missing year or a missing state', () => {
    expect(nationalAggregate(mk(51), 'median_age', 'years', '2024')).toBeNull()
    expect(nationalAggregate(mk(51), 'total_population', 'count', '2019')).toBeNull()
    expect(nationalAggregate(mk(50), 'total_population', 'count', '2024')).toBeNull()
  })
})

describe('readablePlace', () => {
  it('drops the state and tags the place type', () => {
    expect(readablePlace('Lake View town, Alabama')).toEqual({ name: 'Lake View', kind: 'town' })
    expect(readablePlace('Cottondale CDP, Alabama')).toEqual({ name: 'Cottondale', kind: 'unincorporated community' })
    expect(readablePlace('Tuscaloosa County, Alabama')).toEqual({ name: 'Tuscaloosa County', kind: null })
    expect(readablePlace('Alabama')).toEqual({ name: 'Alabama', kind: null })
  })
})

import { sentenceExcerpt } from './shared'
describe('sentenceExcerpt (#2116 round 16)', () => {
  it('keeps the sentence with the highlight and its neighbour, whole', () => {
    const q = 'A girl went missing in South Carolina. She was taken to Arkansas, and they caught her with <mark>flock</mark> cameras. Then the vote came.'
    expect(sentenceExcerpt(q, 170)).toBe('A girl went missing in South Carolina. She was taken to Arkansas, and they caught her with <mark>flock</mark> cameras.')
  })
  it('returns a one-sentence quote unchanged', () => {
    expect(sentenceExcerpt('Only one <mark>line</mark>', 50)).toBe('Only one <mark>line</mark>')
  })
})
