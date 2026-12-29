import { describe, expect, it, vi } from 'vitest'
import { fetchTabCounts, PREVIEW_TYPES } from './searchTabCounts'

describe('fetchTabCounts (#4139)', () => {
  it('sends counts_only and makes no second call when every type is counted', async () => {
    const get = vi.fn().mockResolvedValue({ type_totals: { bills: 17, decisions: 4 }, filters: { state: 'AL' } })
    const out = await fetchTabCounts(get, { q: 'water', state: 'AL' }, ['bills', 'decisions'])
    expect(get).toHaveBeenCalledTimes(1)
    expect(get.mock.calls[0][0]).toMatchObject({ q: 'water', state: 'AL', types: 'bills,decisions', limit: 1, counts_only: 'true' })
    expect(out.type_totals).toEqual({ bills: 17, decisions: 4 })
    expect(out.total_results).toBe(21)
    expect(out.filters).toEqual({ state: 'AL' })
  })

  it('asks only for the types counts_only left out, without counts_only, and merges their real totals', async () => {
    const get = vi
      .fn()
      .mockResolvedValueOnce({ type_totals: { bills: 17 }, org_type_totals: { nonprofit: 3 } })
      .mockResolvedValueOnce({ type_totals: { jurisdictions: 25, leaders: 0, bills: 999 } })
    const out = await fetchTabCounts(get, { q: 'water' }, ['bills', 'jurisdictions'], { facets: 'org_type' })
    expect(get).toHaveBeenCalledTimes(2)
    expect(get.mock.calls[0][0]).toMatchObject({ facets: 'org_type', counts_only: 'true' })
    const second = get.mock.calls[1][0]
    expect(second).toMatchObject({ q: 'water', types: 'jurisdictions', limit: 1 })
    expect(second.counts_only).toBeUndefined()
    // bills keeps the counts_only total; only the missing type is taken from the second call.
    expect(out.type_totals).toEqual({ bills: 17, jurisdictions: 25 })
    expect(out.total_results).toBe(42)
    expect(out.org_type_totals).toEqual({ nonprofit: 3 })
  })

  it('asks for the organization facets again when that count was late, so a fetched length never stands in (#5568)', async () => {
    const get = vi.fn().mockResolvedValueOnce({ type_totals: { bills: 17 } }).mockResolvedValueOnce({ type_totals: { organizations: 120 } })
    const out = await fetchTabCounts(get, { q: 'water' }, ['bills', 'organizations'], { facets: 'org_type' })
    expect(get.mock.calls[1][0]).toMatchObject({ types: 'organizations', facets: 'org_type', limit: 1 })
    expect(out.type_totals).toEqual({ bills: 17, organizations: 120 })
  })

  it('never asks the search API for the legislation browse tab', async () => {
    const get = vi.fn().mockResolvedValue({ type_totals: { bills: 1 } })
    await fetchTabCounts(get, {}, ['bills', 'legislation'])
    expect(get).toHaveBeenCalledTimes(1)
    expect(get.mock.calls[0][0].types).toBe('bills')
  })

  it('sends nothing when only the legislation browse tab is selected', async () => {
    const get = vi.fn()
    const out = await fetchTabCounts(get, { q: 'water' }, ['legislation'])
    expect(get).not.toHaveBeenCalled()
    expect(out.type_totals).toEqual({})
  })

  it('leaves a type out (no made-up zero) when the fallback call fails', async () => {
    const get = vi.fn().mockResolvedValueOnce({ type_totals: { bills: 2 } }).mockRejectedValueOnce(new Error('timeout'))
    const out = await fetchTabCounts(get, { q: 'x' }, ['bills', 'jurisdictions'])
    expect(out.type_totals).toEqual({ bills: 2 })
    expect('jurisdictions' in (out.type_totals ?? {})).toBe(false)
  })

  it('skips the fallback call for types reported in unserved_types (#4330)', async () => {
    const get = vi.fn().mockResolvedValueOnce({
      type_totals: { bills: 4 },
      unserved_types: ['organizations', 'grants'],
    })
    const out = await fetchTabCounts(get, { q: 'museum' }, ['bills', 'organizations', 'grants'])
    expect(get).toHaveBeenCalledTimes(1)
    expect(out.type_totals).toEqual({ bills: 4 })
    expect(out.unserved_types).toEqual(['organizations', 'grants'])
    expect(out.total_results).toBe(4)
  })

  it('skips the fallback call for unscoped grants when no place filter is set (#4949)', async () => {
    const get = vi.fn().mockResolvedValueOnce({ type_totals: { bills: 4 } })
    const out = await fetchTabCounts(get, { q: 'oral health' }, ['bills', 'grants'])
    expect(get).toHaveBeenCalledTimes(1)
    expect(out.type_totals).toEqual({ bills: 4 })
    expect('grants' in (out.type_totals ?? {})).toBe(false)
  })

  it('the typing preview asks for at most four types', () => {
    expect(PREVIEW_TYPES.length).toBeLessThanOrEqual(4)
  })
})
