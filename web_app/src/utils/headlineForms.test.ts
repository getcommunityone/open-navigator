import { describe, expect, it } from 'vitest'
import { agendasHeadline, sitesNoneOperatingHeadline, speakersNoneFound } from './dataStory'
import { noneChoseSentence } from './stanceContinuum'

// #1774: no headline starts "None of the 1 ...". Each says first what there is, then what is missing, and reads right for
// one and for many. No sentence states a count of 0.
const NO_ZERO = /\b0\b/

describe('agendasHeadline (#1774)', () => {
  it('one agenda, its meeting held', () => {
    expect(agendasHeadline(0, 1, 'Alabama')).toBe('In Alabama, 1 meeting agenda names a data center. Its meeting date has passed.')
  })
  it('many agendas, all past', () => {
    expect(agendasHeadline(0, 12, 'Alabama')).toBe('In Alabama, 12 meeting agendas name a data center. All are for meetings whose date has passed.')
  })
  it('some upcoming and some past', () => {
    expect(agendasHeadline(3, 9, 'Alabama')).toBe('In Alabama, 12 meeting agendas name a data center: 3 for upcoming meetings, 9 for past ones.')
    expect(agendasHeadline(1, 1, 'Alabama')).toBe('In Alabama, 2 meeting agendas name a data center: 1 for an upcoming meeting, 1 for a past one.')
  })
  it('all upcoming: no "0 for past ones"', () => {
    expect(agendasHeadline(1, 0, 'Alabama')).toBe('In Alabama, 1 meeting agenda names a data center, for an upcoming meeting.')
    expect(agendasHeadline(4, 0, 'Alabama')).toBe('In Alabama, 4 meeting agendas name a data center, all for upcoming meetings.')
  })
  it('the nation', () => {
    expect(agendasHeadline(0, 1204, null)).toBe('Nationally, 1,204 meeting agendas name a data center. All are for meetings whose date has passed.')
    expect(agendasHeadline(0, 1, null)).toBe('Nationally, 1 meeting agenda names a data center. Its meeting date has passed.')
    expect(agendasHeadline(3, 0, null)).toBe('Nationally, 3 meeting agendas name a data center, all for upcoming meetings.')
    expect(agendasHeadline(20, 1184, null)).toBe('Nationally, 1,204 meeting agendas name a data center: 20 for upcoming meetings, 1,184 for past ones.')
  })
  it('never starts with "None of the" and states no 0', () => {
    for (const [u, p] of [[0, 1], [0, 7], [2, 5], [1, 0], [5, 0]] as const) {
      const s = agendasHeadline(u, p, 'Alabama')
      expect(s).not.toMatch(/^None of the/)
      expect(s).not.toMatch(/^\d/)
      expect(s).not.toMatch(NO_ZERO)
    }
  })
})

describe('sitesNoneOperatingHeadline (#1774)', () => {
  it('one site, planned or under construction', () => {
    expect(sitesNoneOperatingHeadline(1, 1, 'Alabama')).toBe('The 1 data center site in Alabama is planned or under construction, not operating yet.')
  })
  it('many sites, some planned or under construction', () => {
    expect(sitesNoneOperatingHeadline(3, 2, 'Alabama')).toBe('In Alabama, 3 data center sites are listed: none as operating yet, 2 as planned or under construction.')
    expect(sitesNoneOperatingHeadline(3, 1, 'Alabama')).toBe('In Alabama, 3 data center sites are listed: none as operating yet, 1 as planned or under construction.')
  })
  it('none planned either: no "0 are planned"', () => {
    expect(sitesNoneOperatingHeadline(1, 0, 'Alabama')).toBe('The 1 data center site in Alabama is not listed as operating, planned or under construction.')
    expect(sitesNoneOperatingHeadline(4, 0, 'Alabama')).toBe('In Alabama, 4 data center sites are listed: none as operating, planned or under construction.')
    expect(sitesNoneOperatingHeadline(4, 0, 'Alabama')).not.toMatch(NO_ZERO)
  })
  it('the nation, one site', () => {
    expect(sitesNoneOperatingHeadline(1, 1, null)).toBe('The 1 data center site nationally is planned or under construction, not operating yet.')
  })
  it('the nation', () => {
    expect(sitesNoneOperatingHeadline(12, 5, null)).toBe('Nationally, 12 data center sites are listed: none as operating yet, 5 as planned or under construction.')
  })
})

describe('speakersNoneFound (#1774)', () => {
  it('says what was reviewed first, for one and for many', () => {
    expect(speakersNoneFound(1, { stateCode: 'AL', stateName: 'Alabama', city: null })).toBe('The 1 meeting reviewed in Alabama had no public speaker on a data center item.')
    expect(speakersNoneFound(9, { stateCode: 'AL', stateName: 'Alabama', city: null })).toBe('The 9 meetings reviewed in Alabama had no public speaker on a data center item.')
    expect(speakersNoneFound(188)).toBe('The 188 meetings reviewed had no public speaker on a data center item.')
  })
})

describe('noneChoseSentence (#1774)', () => {
  it('one reader', () => {
    expect(noneChoseSentence(1, 'in Alabama', 'Yes')).toBe('The 1 reader in Alabama so far gave a different answer.')
  })
  it('many readers', () => {
    expect(noneChoseSentence(50, 'across the country', 'Disagree')).toBe('No reader across the country has answered disagree so far (50 answers).')
  })
})
