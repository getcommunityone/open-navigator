// Quotes for Home's "What people say at meetings" row (GET /api/meeting-quotes/home, #5492).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type HomeQuote = components['schemas']['HomeQuote']
export type HomeQuotes = components['schemas']['HomeQuotesResponse']

/** For each of the newest topics with both sides on record: one quote for and one against. No speaker is named. */
export async function fetchHomeQuotes(): Promise<HomeQuotes> {
  const { data } = await api.get<HomeQuotes>('/meeting-quotes/home')
  return data
}
