// #4565: the officials list counts the state's real total, names the state, and lets a reader choose a place.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const leaders = Array.from({ length: 100 }, (_, i) => ({
  title: `Official ${i}`,
  metadata: { id: `p${i}`, name: `Official ${i}`, title: 'Council member', jurisdiction: 'Testville Government', state: 'Alabama' },
}))
const searchData = { results: { leaders }, type_totals: { leaders: 878 }, pagination: { total_pages: 9, has_next: true, has_prev: false } }

vi.mock('@tanstack/react-query', () => ({
  useQuery: (opts: { queryKey: unknown[] }) =>
    opts.queryKey[0] === 'people-finder' ? { data: searchData, isLoading: false, error: null } : { data: undefined },
}))
vi.mock('../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }) }))
vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false }) }))
vi.mock('../components/FollowTargetButton', () => ({ default: () => null }))
vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

import PeopleFinder, { officialsSummary } from './PeopleFinder'
import { NEUTRAL_LINE } from '../utils/neutralLine'

describe('PeopleFinder (#4565)', () => {
  it("counts the state's total, names the state in full, and offers to choose a place", () => {
    const out = renderToStaticMarkup(<MemoryRouter><PeopleFinder /></MemoryRouter>).replace(/&#x27;/g, "'")
    expect(out).toContain('Showing 1–100 of 878 officials in Alabama')
    expect(out).toContain(' in Alabama</span>')
    expect(out).toContain("Alabama is shown because you haven't chosen a place yet.")
    expect(out).toContain('Choose your place')
    expect(out).not.toContain('• Page 1 • AL')
    expect(out).not.toContain('default state')
    expect(out).toContain('Page 1 of 9')
    expect(out).toContain(NEUTRAL_LINE)
    // Each name opens the official's own page (#5243).
    expect(out).toContain('href="/person/p0"')
  })

  it('says what a filter shows against the page and the state', () => {
    expect(officialsSummary({ total: 878, shown: 12, onPage: 100, page: 1, stateName: 'Alabama', filtered: true })).toBe(
      'Showing 12 of the 100 officials on this page (878 in Alabama)',
    )
    expect(officialsSummary({ total: 878, shown: 78, onPage: 78, page: 9, stateName: 'Alabama', filtered: false })).toBe(
      'Showing 801–878 of 878 officials in Alabama',
    )
  })

  it('says only what is on the page when the API sends no total', () => {
    expect(officialsSummary({ total: null, shown: 100, onPage: 100, page: 1, stateName: 'Alabama', filtered: false })).toBe(
      'Showing 100 of 100 officials on this page',
    )
  })
})
