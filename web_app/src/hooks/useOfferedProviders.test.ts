import { afterEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchOfferedProviders, offeredOnly, resetOfferedProviders } from './useOfferedProviders'

const LIST = [{ id: 'google' }, { id: 'facebook' }, { id: 'github' }]
const ok = (data: unknown) => ({ data, status: 200, statusText: 'OK' }) as never

afterEach(() => {
  vi.restoreAllMocks()
  resetOfferedProviders()
})

describe('sign-in screens offer only the providers set up on the site (#4086)', () => {
  it('keeps the screen order and drops what the site has not set up', () => {
    expect(offeredOnly(LIST, ['github', 'google'], (p) => p.id).map((p) => p.id)).toEqual(['google', 'github'])
    expect(offeredOnly(LIST, [], (p) => p.id)).toEqual([])
  })

  it('shows every button while the answer is unknown', () => {
    expect(offeredOnly(LIST, null, (p) => p.id)).toEqual(LIST)
  })

  it('asks the API once per page and shares the answer', async () => {
    const get = vi.spyOn(api, 'get').mockResolvedValue(ok({ providers: ['google'] }))
    expect(await fetchOfferedProviders()).toEqual(['google'])
    expect(await fetchOfferedProviders()).toEqual(['google'])
    expect(get).toHaveBeenCalledTimes(1)
    expect(get).toHaveBeenCalledWith('/auth/providers')
  })

  it('a failed or odd answer leaves every button as before', async () => {
    vi.spyOn(api, 'get').mockRejectedValue(new Error('down'))
    expect(await fetchOfferedProviders()).toBeNull()
    resetOfferedProviders()
    vi.spyOn(api, 'get').mockResolvedValue(ok({}))
    expect(await fetchOfferedProviders()).toBeNull()
  })
})
