// @vitest-environment node
import { beforeEach, describe, expect, it, vi } from 'vitest'

const capturedQueries: Array<Record<string, unknown>> = []
const apiGet = vi.fn().mockResolvedValue({ data: { type_totals: {} } })

vi.mock('@tanstack/react-query', () => ({
  useQuery: (opts: Record<string, unknown>) => {
    capturedQueries.push(opts)
    return { data: undefined }
  },
}))

vi.mock('../lib/api', () => ({
  default: { get: (...args: unknown[]) => apiGet(...args) },
}))

import { formatKindCount, kindCountsFromResponses, useHeaderSearchCounts } from './useHeaderSearchCounts'

beforeEach(() => {
  capturedQueries.length = 0
  apiGet.mockClear()
})

describe('kindCountsFromResponses (#5884)', () => {
  it('maps all 7 chip categories from counts_only responses', () => {
    expect(
      kindCountsFromResponses(
        { leaders: 8, meetings: 934, events: 11, decisions: 678, jurisdictions: 5, topics: 574 },
        { nonprofit: 1407, church: 86 },
      ),
    ).toEqual({
      officials: 8,
      meetings: 934,
      events: 11,
      decisions: 678,
      towns: 5,
      topics: 574,
      nonprofits: 1407,
    })
  })

  it('prefers the unscoped nationwide townsTotal over place-scoped jurisdictions', () => {
    expect(kindCountsFromResponses({ jurisdictions: 5, meetings: 934 }, null, 85656)).toEqual({
      meetings: 934,
      towns: 85656,
    })
  })

  it('omits missing, undefined, null, or non-finite counts instead of inventing zero', () => {
    expect(
      kindCountsFromResponses(
        { leaders: undefined, meetings: Number.NaN, events: Number.POSITIVE_INFINITY },
        null,
      ),
    ).toEqual({})
  })

  it('keeps genuine zero counts', () => {
    expect(kindCountsFromResponses({ events: 0 }, { nonprofit: 0 })).toEqual({
      events: 0,
      nonprofits: 0,
    })
  })
})

describe('formatKindCount (#5884)', () => {
  it('formats numbers with separators, preserves 0, and returns null when missing', () => {
    expect(formatKindCount(92058)).toBe('92,058')
    expect(formatKindCount(0)).toBe('0')
    expect(formatKindCount(undefined)).toBeNull()
    expect(formatKindCount(Number.NaN)).toBeNull()
  })
})

describe('useHeaderSearchCounts query behavior (#5884)', () => {
  it('never carries previous-place counts across scope changes via placeholderData', () => {
    useHeaderSearchCounts({ place: { stateCode: 'AL', city: 'Tuscaloosa' }, enabled: true })
    expect(capturedQueries).toHaveLength(3)
    for (const q of capturedQueries) {
      expect(q.placeholderData).toBeUndefined()
    }
    const [main, towns, orgs] = capturedQueries
    expect(main.queryKey).toEqual(['header-search-counts', 'main', 'AL', '', 'Tuscaloosa'])
    expect(towns.queryKey).toEqual(['header-search-counts', 'towns'])
    expect(towns.enabled).toBe(true)
    expect(orgs.queryKey).toEqual(['header-search-counts', 'nonprofits', 'AL', '', 'Tuscaloosa'])

    capturedQueries.length = 0
    useHeaderSearchCounts({ place: {}, enabled: true })
    expect(capturedQueries[0].queryKey).toEqual(['header-search-counts', 'main', '', '', ''])
    expect(capturedQueries[1].enabled).toBe(false)
    expect(capturedQueries[2].queryKey).toEqual(['header-search-counts', 'nonprofits', '', '', ''])
  })

  it('forwards AbortSignal to api.get so closing or changing scope cancels in-flight scans', async () => {
    useHeaderSearchCounts({ place: { stateCode: 'AL', city: 'Tuscaloosa' }, enabled: true })
    const controller = new AbortController()
    for (const q of capturedQueries) {
      const fn = q.queryFn as (ctx: { signal: AbortSignal }) => Promise<unknown>
      await fn({ signal: controller.signal })
    }
    expect(apiGet).toHaveBeenCalledTimes(3)
    for (const call of apiGet.mock.calls) {
      expect(call[0]).toBe('/search')
      expect(call[1].signal).toBe(controller.signal)
      expect(call[1].params.counts_only).toBe('true')
    }
  })
})
