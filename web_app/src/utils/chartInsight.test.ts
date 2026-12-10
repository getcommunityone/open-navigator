import { describe, expect, it } from 'vitest'
import { mapMeetingTotals, pickInsight, type InsightInput } from './chartInsight'

// Test-only fixtures: nothing here is served by the app.
const base: InsightInput = { subject: 'short-term rentals', place: 'Florida', totalMeetings: 47, topPlaces: ['Orange', 'Hillsborough'] }

describe('pickInsight', () => {
  it('leads with a rise in heat', () => {
    const r = pickInsight({ ...base, heatByYear: [{ year: '2025', mean: 1.4, rated: 40 }, { year: '2026', mean: 2.9, rated: 55 }], years: [] })
    expect(r.kind).toBe('heat')
    expect(r.title).toContain('getting heated')
    expect(r.title).toContain('doubled')
    expect(r.support).toContain('55 rated')
  })
  it('reports a fall in heat', () => {
    const r = pickInsight({ ...base, heatByYear: [{ year: '2025', mean: 3.8, rated: 40 }, { year: '2026', mean: 2.9, rated: 55 }] })
    expect(r.kind).toBe('heat')
    expect(r.title).toContain('cooling')
    expect(r.title).toContain('fell from 3.8 to 2.9 in 2026')
  })
  it('ignores a small dip in heat', () => {
    expect(pickInsight({ ...base, heatByYear: [{ year: '2025', mean: 3.7, rated: 100 }, { year: '2026', mean: 3.6, rated: 1321 }] }).kind).toBe('volume')
  })
  it('does not call thin heat data a headline', () => {
    expect(pickInsight({ ...base, heatByYear: [{ year: '2025', mean: 1, rated: 3 }, { year: '2026', mean: 3, rated: 4 }] }).kind).toBe('volume')
  })
  it('names officials siding against the public', () => {
    const r = pickInsight({ ...base, officials: { meetings: 6, read: 9 } })
    expect(r.kind).toBe('officials')
    expect(r.title).toBe('Florida officials sided against the public in 6 of 9 short-term rentals meetings')
  })
  it('names the nation\'s officials in a sentence that reads as one (#1760)', () => {
    // The place is "the United States" for the nation: dropped in as it stands, the title began "the United States officials".
    const r = pickInsight({ subject: 'data centers', place: 'the United States', officials: { meetings: 23 } })
    expect(r.kind).toBe('officials')
    expect(r.title).toBe('U.S. officials sided against the public in 23 meetings on data centers')
    const read = pickInsight({ subject: 'data centers', place: 'the United States', officials: { meetings: 23, read: 60 } })
    expect(read.title).toBe('U.S. officials sided against the public in 23 of 60 data centers meetings')
  })
  it('ignores officials below the minimum', () => {
    expect(pickInsight({ ...base, officials: { meetings: 2, read: 3 } }).kind).toBe('volume')
  })
  it('reports a sharp rise in share, never a raw partial-year count', () => {
    const years = [{ year: '2025', meetings: 20, share: 0.02 }, { year: '2026', meetings: 18, share: 0.031 }]
    const r = pickInsight({ ...base, years })
    expect(r.kind).toBe('attention')
    expect(r.title).toContain('up 55%')
    expect(pickInsight({ ...base, years: [{ year: '2025', meetings: 20 }, { year: '2026', meetings: 40 }] }).kind).toBe('volume')
  })
  it('reports a clear public lean', () => {
    const r = pickInsight({ ...base, lean: { unit: 'meetings', against: 8, for: 1, other: 1 } })
    expect(r.kind).toBe('lean')
    expect(r.title).toBe('The public mostly opposed short-term rentals: 8 of 10 meetings where the public spoke')
  })
  it('says "mostly" only at 60% or more; a closer split gives the share (#2275)', () => {
    const r = pickInsight({ ...base, lean: { unit: 'speakers', against: 284, for: 200, other: 42 } })
    expect(r.title).toBe('More of the public opposed short-term rentals than supported it: 284 of 526 speakers (54%)')
    expect(r.title).not.toMatch(/mostly/)
  })
  it('adds the top concern only when the evidence is there', () => {
    const lean = { unit: 'speakers' as const, against: 30, for: 5, other: 5 }
    const withC = pickInsight({ ...base, lean, concern: { label: 'noise', count: 12, of: 30, basis: 'opposing' } })
    expect(withC.title).toContain('noise leads the complaints')
    expect(withC.support).toContain('12 of 30 opposing turns')
    const weak = pickInsight({ ...base, lean, concern: { label: 'noise', count: 2, of: 30, basis: 'opposing' } })
    expect(weak.title).not.toMatch(/leads|driven|because/)
    expect(pickInsight({ ...base, lean }).title).not.toMatch(/leads|driven|because/)
  })
  it('falls back to volume and place, then to a plain description', () => {
    expect(pickInsight(base).title).toBe('Short-term rentals came up in 47 meetings in Florida, most in Orange and Hillsborough')
    expect(pickInsight({ ...base, totalMeetings: 0 })).toMatchObject({ kind: 'none', title: 'Short-term rentals meetings · Florida' })
  })
  it('keeps titles near 90 characters', () => {
    const r = pickInsight({ ...base, subject: 'water fluoridation programs', place: 'the United States', lean: { unit: 'speakers', against: 30, for: 2, other: 0 }, concern: { label: 'health effects of the additive', count: 20, of: 30, basis: 'opposing' } })
    expect(r.title.length).toBeLessThanOrEqual(90)
  })
})

describe('mapMeetingTotals (#1705)', () => {
  it('states the full count and the unplaced difference only when above 0', () => {
    expect(mapMeetingTotals(1831, 1859)).toEqual({ total: 1859, unplaced: 28 })
    // Review of #1716: with no state rows at all, nothing can be called unplaced.
    expect(mapMeetingTotals(0, 1859)).toEqual({ total: 1859, unplaced: 0 })
    expect(mapMeetingTotals(1859, 1859)).toEqual({ total: 1859, unplaced: 0 })
    expect(mapMeetingTotals(1831, null)).toEqual({ total: 1831, unplaced: 0 })
    expect(mapMeetingTotals(1831, 1000)).toEqual({ total: 1831, unplaced: 0 })
  })
})

// A map's title describes the map (owner, 2026-12-04: "a weird title thing to focus on for the 3000 meetings"): the
// public's lean when it clears its minimum, else how many meetings; never the officials, heat or trend finding.
describe('pickInsight for a map', () => {
  it('leads with the lean, not the officials finding', () => {
    const t = pickInsight({ subject: 'data centers', place: 'the United States', totalMeetings: 2578, officials: { meetings: 23 }, lean: { unit: 'meetings', against: 283, for: 14, other: 44 } }, { map: true })
    expect(t.kind).toBe('lean')
  })
  it('falls back to how many meetings', () => {
    const t = pickInsight({ subject: 'animal shelters', place: 'Alabama', totalMeetings: 449, officials: { meetings: 12 } }, { map: true })
    expect(t.title).toBe('Animal shelters came up in 449 meetings in Alabama')
  })
  it('says the period the counts cover, and leaves all time unsaid (#3036)', () => {
    const base3: InsightInput = { subject: 'short-term rentals', place: 'Alabama', totalMeetings: 12 }
    expect(pickInsight({ ...base3, period: 'the past 3 months' }, { map: true }).title).toBe('Short-term rentals came up in 12 meetings in Alabama in the past 3 months')
    expect(pickInsight({ ...base3, period: null }, { map: true }).title).toBe('Short-term rentals came up in 12 meetings in Alabama')
    // A long title drops its "most in" clause, never the period.
    const long = pickInsight({ ...base3, period: 'the past 3 months', topPlaces: ['Baldwin County', 'Jefferson County'] }, { map: true }).title
    expect(long).toBe('Short-term rentals came up in 12 meetings in Alabama in the past 3 months')
    const lean = pickInsight({ ...base3, period: 'the past year', lean: { unit: 'comments', against: 15, for: 5, other: 7 } }, { map: true })
    expect(lean.title).toBe('More of the public opposed short-term rentals than supported it in the past year: 15 of 27 public comments (56%)')
    expect(lean.support).toBe('15 of 27 public comments were against in the past year.')
    expect(pickInsight({ subject: 'short-term rentals', place: 'Alabama', totalMeetings: 0, period: 'the past 3 months' }, { map: true }).title).toBe('Short-term rentals meetings · Alabama · the past 3 months')
  })
})
