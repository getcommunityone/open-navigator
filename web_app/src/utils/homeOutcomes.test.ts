import { describe, expect, it } from 'vitest'
import { BALLOT_NEEDS_STATE, kpiRowReading, NOT_TRACKED, outcomeCardHref, rowIsLink, type OutcomeCard } from './homeOutcomes'

const AL = { stateCode: 'AL', city: null }

describe('outcomeCardHref: each row opens the list it counts (#2594)', () => {
  it('data centers (the Data Center Story)', () => {
    expect(outcomeCardHref('data-centers', AL, 'meetings')).toBe('/stories/data-centers?state=AL&screen=meetings')
    expect(outcomeCardHref('data-centers', AL, 'votes')).toBe('/stories/data-centers?state=AL&screen=outcomes')
    expect(outcomeCardHref('data-centers', AL, 'upcoming')).toBe('/stories/data-centers?state=AL&screen=upcoming')
    // Its open state bills are listed on its Coming up screen.
    expect(outcomeCardHref('data-centers', AL, 'bills')).toBe('/stories/data-centers?state=AL&screen=upcoming')
    expect(outcomeCardHref('data-centers', AL, 'news')).toBe('/stories/data-centers?state=AL&screen=overview#news')
    // The Data Center Story has no ballot screen: no link rather than a generic page.
    expect(outcomeCardHref('data-centers', AL, 'ballot')).toBeNull()
  })

  it('a topic story', () => {
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'meetings')).toBe('/stories/homelessness-and-shelters?state=AL&screen=said')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'votes')).toBe('/stories/homelessness-and-shelters?state=AL&screen=outcomes')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'upcoming')).toBe('/stories/homelessness-and-shelters?state=AL&screen=upcoming')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'bills')).toBe('/stories/homelessness-and-shelters?state=AL&screen=bills')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'ballot')).toBe('/stories/homelessness-and-shelters?state=AL&screen=ballot')
    expect(outcomeCardHref('homelessness-and-shelters', AL, 'news')).toBe('/stories/homelessness-and-shelters?state=AL&screen=overview#news')
  })

  it('carries the city only with its state, and national has no place', () => {
    expect(outcomeCardHref('data-centers', { stateCode: 'AL', city: 'Tuscaloosa' }, 'meetings')).toBe('/stories/data-centers?state=AL&city=Tuscaloosa&screen=meetings')
    expect(outcomeCardHref('data-centers', { stateCode: null, city: 'Tuscaloosa' }, 'meetings')).toBe('/stories/data-centers?screen=meetings')
  })
})

describe('rowIsLink: a row whose count is 0 or "—" is not a link (#2594)', () => {
  it('links only a real count above zero', () => {
    expect(rowIsLink({ value: 3 })).toBe(true)
    expect(rowIsLink({ value: 0 })).toBe(false)
    expect(rowIsLink({ value: null })).toBe(false)
  })
})

import { pastBills, pastMeasures, upcomingMeasures } from './homeOutcomes'

describe('past vs upcoming split (#3316)', () => {
  it('bills: enacted and failed are past, pending and one-chamber are not', () => {
    expect(pastBills({ enacted: 3, passed_chamber: 1, pending: 2, failed: 2 })).toMatchObject({ value: 5, display: '3 · 2' })
    expect(pastBills({ passed_chamber: 1 })).toMatchObject({ value: 0, display: '0 · 0' })
  })
  it('bills: no status counts served is null; a status left out of served counts is 0', () => {
    expect(pastBills(undefined).value).toBeNull()
    expect(pastBills({}).display).toBe('0 · 0')
    expect(pastBills(null).value).toBeNull()
  })
  it('measures: upcoming and past come from the served counts', () => {
    const c = { passed: 1, failed: 1, upcoming: 2, result_not_loaded: 1 }
    expect(upcomingMeasures(c)).toBe(2)
    expect(pastMeasures(c)).toMatchObject({ value: 2, display: '1 · 1', notLoaded: 1 })
  })
  it('measures: missing counts are null', () => {
    expect(upcomingMeasures(undefined)).toBeNull()
    expect(pastMeasures(undefined).value).toBeNull()
  })
})

// #3481: the compact row's number and phrase read together. Test stand-ins, not warehouse figures.
describe('kpiRowReading (#3481)', () => {
  const card = (o: Partial<OutcomeCard>): OutcomeCard => ({ key: 'votes', eyebrow: 'Votes', value: 0, line: '', screen: 'votes', group: 'past', ...o })
  it('says one or many by the number', () => {
    expect(kpiRowReading(card({ value: 36 }))).toEqual({ num: '36', label: 'votes' })
    expect(kpiRowReading(card({ value: 1 }))).toEqual({ num: '1', label: 'vote' })
    expect(kpiRowReading(card({ key: 'bills', eyebrow: 'State bills pending', value: 1 })).label).toBe('state bill pending')
    expect(kpiRowReading(card({ key: 'upcoming', eyebrow: 'Coming up', value: 0 })).label).toBe('meetings coming up')
    expect(kpiRowReading(card({ key: 'news', eyebrow: 'News', value: 7 })).label).toBe('news stories')
    expect(kpiRowReading(card({ key: 'locations', eyebrow: 'Data center sites', value: 28 })).label).toBe('data center sites')
    expect(kpiRowReading(card({ key: 'ballot', eyebrow: 'Ballot measures ahead', value: 0 })).label).toBe('ballot measures ahead')
  })
  it('a row the topic has no source for says so in words, with no number; a row still loading keeps "—" (#3497)', () => {
    expect(kpiRowReading(card({ value: null, line: NOT_TRACKED }))).toEqual({ num: '', label: 'No votes tracked yet' })
    expect(kpiRowReading(card({ key: 'ballot-past', eyebrow: 'Past ballot measures', value: null, line: NOT_TRACKED }))).toEqual({ num: '', label: 'No past ballot measures tracked yet' })
    expect(kpiRowReading(card({ value: null, line: 'Loading…' }))).toEqual({ num: '\u2014', label: 'votes' })
    // a real 0 stays a number even if the words say not tracked
    expect(kpiRowReading(card({ value: 0, line: NOT_TRACKED })).num).toBe('0')
  })
  it('past bills say how many passed and failed in one phrase', () => {
    expect(kpiRowReading(card({ key: 'bills-past', eyebrow: 'State bills passed \u00b7 failed', value: 5, passed: 3, failed: 2 }))).toEqual({ num: '3', label: 'state bills passed, 2 failed' })
    expect(kpiRowReading(card({ key: 'bills-past', eyebrow: 'State bills passed \u00b7 failed', value: 0, passed: 0, failed: 0 }))).toEqual({ num: '0', label: 'state bills passed, 0 failed' })
  })
  it('nationally, the ballot rows ask for a state instead of a dash (release review 2026-12-18)', () => {
    const ballot = (key: 'ballot' | 'ballot-past', line: string) => card({ key, eyebrow: key, value: null, line, screen: 'ballot' })
    expect(kpiRowReading(ballot('ballot', BALLOT_NEEDS_STATE))).toEqual({ num: '', label: 'Ballot measures ahead: pick a state' })
    expect(kpiRowReading(ballot('ballot-past', BALLOT_NEEDS_STATE))).toEqual({ num: '', label: 'Past ballot measures: pick a state' })
    // Loading, a failed load, or no election dates are not "pick a state": they keep the dash.
    expect(kpiRowReading(ballot('ballot', '')).num).toBe('\u2014')
    expect(kpiRowReading(ballot('ballot', 'Could not be loaded right now. Try again below.')).num).toBe('\u2014')
    expect(kpiRowReading(ballot('ballot', 'Election dates are not available here yet.')).num).toBe('\u2014')
  })
  it('a row still loading keeps the dash, never a made-up 0', () => {
    expect(kpiRowReading(card({ value: null }))).toEqual({ num: '\u2014', label: 'votes' })
    expect(kpiRowReading(card({ key: 'bills-past', eyebrow: 'State bills passed \u00b7 failed', value: null, passed: null }))).toEqual({ num: '\u2014', label: 'state bills passed or failed' })
  })
})
