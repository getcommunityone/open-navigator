import { renderToStaticMarkup } from 'react-dom/server'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

import api from '../lib/api'
import ZipSplitQuestions from './ZipSplitQuestions'
import {
  allRequiredAnswered,
  fetchZipLookup,
  hasSchoolQuestion,
  keepsSchoolDistrict,
  locationFromAnswer,
  planZipLookup,
  requiredQuestions,
  savesOnAnswer,
  sharePercent,
  type ZipLookup,
} from '../utils/zipLookup'

const base = { state: 'AL', county: 'Tuscaloosa County', city: 'Northport' }
const lookup = (over: Partial<ZipLookup>): ZipLookup => ({
  zip: '35401', available: true, resolved: [], questions: [], special_districts: [], ...over,
})

describe('ZIP split question (#2927)', () => {
  beforeEach(() => vi.mocked(api.get).mockReset())

  it('whole ZIP: resolves with no question', () => {
    const l = lookup({ resolved: [{ layer: 'place', jurisdiction_id: 'p1', name: 'Tuscaloosa' }] })
    expect(planZipLookup(l)).toBe('resolve')
    expect(locationFromAnswer(base, { name: 'Tuscaloosa', jurisdiction_id: 'p1' }, null)).toMatchObject({ city: 'Tuscaloosa', state: 'AL', jurisdiction_id: 'p1' })
  })

  it('partial city: two choices, each with its real share', () => {
    const questions = [{
      layer: 'place',
      choices: [
        { jurisdiction_id: 'p1', name: 'Tuscaloosa', population_share: 0.62 },
        { jurisdiction_id: 'c1', name: 'Tuscaloosa County (unincorporated)', population_share: 0.38 },
      ],
    }]
    expect(planZipLookup(lookup({ questions }))).toBe('ask')
    const h = renderToStaticMarkup(
      <ZipSplitQuestions zip="35401" questions={questions} answers={{}} onAnswer={() => {}} />,
    )
    expect(h).toContain('Is your home inside Tuscaloosa city limits?')
    expect(h).toContain('62% of ZIP 35401')
    expect(h).toContain('38% of ZIP 35401')
    expect(h).toContain('Yes, Tuscaloosa')
    expect(h).toContain('No, outside the city, in Tuscaloosa County')
    expect(locationFromAnswer(base, { name: 'Other County (unincorporated)', jurisdiction_id: 'c2' }, null)).toMatchObject({
      city: '', county: 'Other County', granularity: 'county', jurisdiction_id: 'c2',
    })
  })

  it('multi-city ZIP: one button per city', () => {
    const questions = [{
      layer: 'place',
      choices: [
        { jurisdiction_id: 'a', name: 'Aville', population_share: 0.5 },
        { jurisdiction_id: 'b', name: 'Bville', label: 'Bville (town)', population_share: 0.3 },
        { jurisdiction_id: 'c', name: 'Cville', population_share: 0.2 },
      ],
    }]
    const h = renderToStaticMarkup(
      <ZipSplitQuestions zip="35401" questions={questions} answers={{ place: 'b' }} onAnswer={() => {}} />,
    )
    expect(h).toContain('Which city or town is your home in?')
    expect(h).toContain('Bville (town)')
    expect((h.match(/<button/g) ?? []).length).toBe(3)
    expect(h).toContain('aria-pressed="true"')
  })

  it('available:false or a failed call falls back to the geocoder flow', async () => {
    vi.mocked(api.get).mockResolvedValueOnce({ data: { zip: '35401', available: false, resolved: [], questions: [] } } as never)
    const l = await fetchZipLookup('35401')
    expect(l.available).toBe(false)
    expect(planZipLookup(l)).toBe('fallback')
    expect(planZipLookup(null)).toBe('fallback')
    expect(planZipLookup(lookup({}))).toBe('fallback')
  })

  it('never rounds a real share to 0% or 100%', () => {
    expect(sharePercent(0.004)).toBe('<1%')
    expect(sharePercent(0.996)).toBe('>99%')
    expect(sharePercent(0.5)).toBe('50%')
  })
})

describe('school district is opt-in (owner, #4674)', () => {
  const questions = [
    {
      layer: 'place',
      choices: [
        { jurisdiction_id: 't', name: 'Tuscaloosa', population_share: 0.87 },
        { jurisdiction_id: 'n', name: 'Northport', population_share: 0.13 },
      ],
    },
    {
      layer: 'school_district',
      choices: [
        { jurisdiction_id: 'sc', name: 'Tuscaloosa City School District', population_share: 0.86 },
        { jurisdiction_id: 'sk', name: 'Tuscaloosa County School District', population_share: 0.14 },
      ],
    },
  ]

  it('offers an unticked box and hides the school question by default', () => {
    const h = renderToStaticMarkup(
      <ZipSplitQuestions zip="35406" questions={questions} answers={{}} onAnswer={() => {}} onWantSchool={() => {}} />,
    )
    expect(h).toContain('Which city or town is your home in?')
    expect(h).toContain('Also choose my school district')
    expect(h).toMatch(/type="checkbox"/)
    expect(h).not.toMatch(/checked=""/)
    expect(h).not.toContain('Which school district is your home in?')
    expect(h).not.toContain('Tuscaloosa City School District')
  })

  it('shows the school question once the box is ticked', () => {
    const h = renderToStaticMarkup(
      <ZipSplitQuestions zip="35406" questions={questions} answers={{}} onAnswer={() => {}} wantSchool onWantSchool={() => {}} />,
    )
    expect(h).toMatch(/checked=""/)
    expect(h).toContain('Which school district is your home in?')
    expect(h).toContain('86% of ZIP 35406')
  })

  it('without onWantSchool, never offers the box or the school question', () => {
    const h = renderToStaticMarkup(<ZipSplitQuestions zip="35406" questions={questions} answers={{}} onAnswer={() => {}} />)
    expect(h).not.toContain('Also choose my school district')
    expect(h).not.toContain('Which school district is your home in?')
  })

  it('the town alone is enough unless the box is ticked', () => {
    expect(hasSchoolQuestion(questions)).toBe(true)
    expect(hasSchoolQuestion(questions.slice(0, 1))).toBe(false)
    expect(requiredQuestions(questions, false).map((q) => q.layer)).toEqual(['place'])
    expect(requiredQuestions(questions, true).map((q) => q.layer)).toEqual(['place', 'school_district'])
    expect(allRequiredAnswered(questions, {}, false)).toBe(false)
    expect(allRequiredAnswered(questions, { place: 't' }, false)).toBe(true)
    expect(allRequiredAnswered(questions, { place: 't' }, true)).toBe(false)
    expect(allRequiredAnswered(questions, { place: 't', school_district: 'sc' }, true)).toBe(true)
    // A ZIP split only by school district: nothing is required, so the reader can go on without choosing.
    expect(allRequiredAnswered(questions.slice(1), {}, false)).toBe(true)
  })

  it('the picker waits for Find My Community while the box is unticked, and saves at once otherwise', () => {
    // Box offered, unticked: answering the town does not save; the button does, with no school district.
    expect(savesOnAnswer(questions, { place: 't' }, false)).toBe(false)
    expect(keepsSchoolDistrict(questions, false)).toBe(false)
    // Box ticked: saves once both are answered, with the school district.
    expect(savesOnAnswer(questions, { place: 't' }, true)).toBe(false)
    expect(savesOnAnswer(questions, { place: 't', school_district: 'sc' }, true)).toBe(true)
    expect(keepsSchoolDistrict(questions, true)).toBe(true)
    // No school split: answering the town saves at once, and a resolved school district is kept, as before.
    const townOnly = questions.slice(0, 1)
    expect(savesOnAnswer(townOnly, {}, false)).toBe(false)
    expect(savesOnAnswer(townOnly, { place: 'n' }, false)).toBe(true)
    expect(keepsSchoolDistrict(townOnly, false)).toBe(true)
  })
})
