import { renderToStaticMarkup } from 'react-dom/server'
import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

import api from '../lib/api'
import ZipSplitQuestions from './ZipSplitQuestions'
import { fetchZipLookup, locationFromAnswer, planZipLookup, sharePercent, type ZipLookup } from '../utils/zipLookup'

const base = { state: 'AL', county: 'Tuscaloosa County', city: 'Northport' }
const lookup = (over: Partial<ZipLookup>): ZipLookup => ({
  zip: '35401', available: true, resolved: [], questions: [], special_districts: [], ...over,
})

describe('ZIP split question (#2927)', () => {
  beforeEach(() => vi.mocked(api.get).mockReset())

  it('whole ZIP: resolves with no question', () => {
    const l = lookup({ resolved: [{ layer: 'place', jurisdiction_id: 'p1', name: 'Tuscaloosa' }] })
    expect(planZipLookup(l)).toBe('resolve')
    expect(locationFromAnswer(base, 'Tuscaloosa', null)).toMatchObject({ city: 'Tuscaloosa', state: 'AL' })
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
    expect(h).toContain('Tuscaloosa County (unincorporated)')
    expect(locationFromAnswer(base, 'Tuscaloosa County (unincorporated)', null)).toMatchObject({
      city: '', granularity: 'county',
    })
  })

  it('multi-city ZIP: one button per city', () => {
    const questions = [{
      layer: 'place',
      choices: [
        { jurisdiction_id: 'a', name: 'Aville', population_share: 0.5 },
        { jurisdiction_id: 'b', name: 'Bville', population_share: 0.3 },
        { jurisdiction_id: 'c', name: 'Cville', population_share: 0.2 },
      ],
    }]
    const h = renderToStaticMarkup(
      <ZipSplitQuestions zip="35401" questions={questions} answers={{ place: 'b' }} onAnswer={() => {}} />,
    )
    expect(h).toContain('Which city is your home in?')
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
