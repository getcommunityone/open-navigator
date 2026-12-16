import { describe, expect, it, vi } from 'vitest'

const get = vi.fn()
vi.mock('../lib/api', () => ({ default: { get: (...a: unknown[]) => get(...a) } }))

import { fetchStateIncomeTax } from './localFinance'

describe('fetchStateIncomeTax (#353)', () => {
  it('asks for the state, income and filing status', async () => {
    get.mockResolvedValueOnce({ data: { state_code: 'AL', estimated_tax: 1 } })
    const out = await fetchStateIncomeTax({ state: 'AL', income: 65000 })
    expect(out?.state_code).toBe('AL')
    expect(get).toHaveBeenCalledWith('/local-finance/state-income-tax', {
      params: { state: 'AL', income: 65000, filing_status: 'single' },
    })
  })

  it('turns a 404 (no brackets loaded) into null so the line hides', async () => {
    get.mockRejectedValueOnce({ response: { status: 404 } })
    await expect(fetchStateIncomeTax({ state: 'TX', income: 65000 })).resolves.toBeNull()
  })

  it('lets other errors through', async () => {
    get.mockRejectedValueOnce({ response: { status: 500 } })
    await expect(fetchStateIncomeTax({ state: 'AL', income: 1 })).rejects.toBeTruthy()
  })
})
