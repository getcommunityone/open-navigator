import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const get = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { get } }))
const reader = vi.hoisted(() => ({ place: null as { state: string; city: string } | null }))
vi.mock('../../contexts/LocationContext', () => ({ useSavedLocation: () => reader.place }))

import SchoolsNamed from './SchoolsNamed'
import { fetchSchools, mayNameSchool, schoolKind, schoolLine, SCHOOLS_OFFERED, type SchoolLookup, type SchoolNamed } from '../../utils/schoolLookup'

const school = (over: Partial<SchoolNamed> = {}): SchoolNamed => ({
  ncessch: '1', name: 'Testburg Elementary School', school_type: 'Regular School', is_charter: false, city: 'Testburg',
  state_code: 'AL', state: 'Alabama', run_by: 'Sample County School District', school_district_jurisdiction_id: 'sample_sd_01', ...over,
})
const answer = (over: Partial<SchoolLookup> = {}): SchoolLookup => ({ available: true, state_code: null, total: 1, items: [school()], ...over })

/** Drawn from the answer kept under the very question the page asks. */
const draw = (data: SchoolLookup, props: { q?: string; state?: string; city?: string } = {}, near: [string, string] = [props.state ?? '', props.city ?? '']) => {
  const { q = 'testburg elementary', state = '', city = '' } = props
  const qc = new QueryClient()
  qc.setQueryData(['search-schools', `${q}|${state}`, ...near, SCHOOLS_OFFERED], data)
  return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><SchoolsNamed q={q} state={state} city={city} /></MemoryRouter></QueryClientProvider>)
}

beforeEach(() => {
  reader.place = null
  get.mockReset()
})

describe('schools with the name searched for (#5832)', () => {
  it('open the page of the district that runs them, and say what and where they are', () => {
    const out = draw(answer())
    expect(out).toContain('href="/jurisdiction/sample_sd_01"')
    expect(out).toContain('Testburg Elementary School')
    expect(out).toContain('Public school in Testburg, Alabama')
    expect(out).toContain('Run by Sample County School District')
    expect(out).toContain('Open the school district’s page')
  })

  it('link nowhere when the district has no page', () => {
    const out = draw(answer({ items: [school({ school_district_jurisdiction_id: null, run_by: 'Test Charter Group', is_charter: true })] }))
    expect(out).not.toContain('<a ')
    expect(out).toContain('Run by Test Charter Group')
    expect(out).toContain('We don’t have a page for who runs this school.')
  })

  it('say the place they are counted in, and how many more there are', () => {
    const items = ['1', '2', '3'].map((ncessch) => school({ ncessch }))
    expect(draw(answer({ total: 1215, items }))).toContain('1,215 public schools match this name across the country')
    expect(draw(answer({ total: 1215, items }))).toContain('Show more (1,212 not shown)')
    const inState = draw(answer({ total: 3, items, state_code: 'AL' }), { state: 'AL', city: 'Tuscaloosa' })
    expect(inState).toContain('3 public schools match this name in Alabama')
    expect(inState).not.toContain('Show more')
    expect(draw(answer({ state_code: 'AL' }), { state: 'AL' })).toContain('1 public school matches this name in Alabama')
  })

  it('show nothing when no school has the name', () => {
    expect(draw(answer({ total: 0, items: [] }))).toBe('')
  })

  it('put the reader’s own place first in a search of the whole country, never their town in another state', () => {
    reader.place = { state: 'AL', city: 'Testburg' }
    expect(draw(answer(), {}, ['AL', 'Testburg'])).toContain('Testburg Elementary School')
    expect(draw(answer({ state_code: 'GA' }), { state: 'GA' }, ['GA', ''])).toContain('Testburg Elementary School')
  })
})

describe('the school lookup', () => {
  it('asks with the state filter and the reader’s place', async () => {
    get.mockResolvedValue({ data: answer() })
    await fetchSchools({ q: ' testburg elementary ', state: 'AL', nearState: 'AL', nearCity: '', limit: 3 })
    expect(get).toHaveBeenCalledWith('/lookup/school', { params: { q: 'testburg elementary', state: 'AL', near_state: 'AL', near_city: undefined, limit: 3 } })
  })

  it('is not asked about one word', () => {
    expect(mayNameSchool('elementary')).toBe(false)
    expect(mayNameSchool('parks ')).toBe(false)
    expect(mayNameSchool('Buhl Elementary')).toBe(true)
  })

  it('names the kind of school in plain words, and a town out of capitals', () => {
    expect(schoolKind({ school_type: 'Regular School', is_charter: true })).toBe('Public charter school')
    expect(schoolKind({ school_type: 'Career and Technical School', is_charter: false })).toBe('Public career and technical school')
    expect(schoolLine(school({ city: 'ANN ARBOR', state: 'Michigan' }))).toBe('Public school in Ann Arbor, Michigan')
    expect(schoolLine(school({ city: null }))).toBe('Public school in Alabama')
  })
})
