import { describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchHomeQuotes } from './meetingQuotes'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: { items: [], reason: 'no quotes yet' } })) } }))

describe('fetchHomeQuotes (#5492)', () => {
  it('asks GET /meeting-quotes/home, with nothing of the reader’s in it, and gives the answer back', async () => {
    const answer = await fetchHomeQuotes()
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(api.get).toHaveBeenCalledWith('/meeting-quotes/home')
    expect(answer).toEqual({ items: [], reason: 'no quotes yet' })
  })
})
