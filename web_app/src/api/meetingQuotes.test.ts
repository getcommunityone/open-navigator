import { describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchHomeQuotes, fetchTopicQuotes } from './meetingQuotes'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: { items: [], reason: 'no quotes yet' } })) } }))

describe('fetchHomeQuotes (#5492)', () => {
  it('asks GET /meeting-quotes/home, with nothing of the reader’s in it but a state, and gives the answer back', async () => {
    const answer = await fetchHomeQuotes()
    expect(api.get).toHaveBeenCalledTimes(1)
    expect(api.get).toHaveBeenCalledWith('/meeting-quotes/home', undefined)
    expect(answer).toEqual({ items: [], reason: 'no quotes yet' })
    await fetchHomeQuotes('AL')
    expect(api.get).toHaveBeenLastCalledWith('/meeting-quotes/home', { params: { state: 'AL' } })
  })
})

describe('fetchTopicQuotes (#5567)', () => {
  it('asks for one topic, and for a state only when one is picked', async () => {
    await fetchTopicQuotes({ topic: 'data-centers' })
    expect(api.get).toHaveBeenLastCalledWith('/meeting-quotes', { params: { topic: 'data-centers' } })
    await fetchTopicQuotes({ topic: 'data-centers', state: 'GA', limit: 60 })
    expect(api.get).toHaveBeenLastCalledWith('/meeting-quotes', { params: { topic: 'data-centers', state: 'GA', limit: '60' } })
  })
})
