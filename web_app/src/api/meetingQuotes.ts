// Quotes for Home's "What people say at meetings" row (GET /api/meeting-quotes/home, #5492) and its page (#5567).
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type HomeQuote = components['schemas']['HomeQuote']
export type HomeQuotes = components['schemas']['HomeQuotesResponse']

/**
 * For each of the newest topics with both sides on record: one quote for and one against. No speaker is named. With `state`,
 * that state's own when it has any, else the whole country's: the answer's `state_code` says which.
 */
export async function fetchHomeQuotes(state?: string | null): Promise<HomeQuotes> {
  const { data } = await api.get<HomeQuotes>('/meeting-quotes/home', state ? { params: { state } } : undefined)
  return data
}

export type TopicQuote = components['schemas']['TopicQuote']
export type QuestionQuotes = components['schemas']['QuestionQuotes']
export type TopicQuotes = components['schemas']['TopicQuotesResponse']

/** One topic's quotes from public speakers, by question and side, newest first; the questions with both sides lead. `townId`: that
 *  town's own governments only (#5831). */
export async function fetchTopicQuotes(o: { topic: string; state?: string | null; townId?: string | null; limit?: number }): Promise<TopicQuotes> {
  const params: Record<string, string> = { topic: o.topic }
  if (o.townId) params.town_id = o.townId
  else if (o.state) params.state = o.state
  if (o.limit) params.limit = String(o.limit)
  const { data } = await api.get<TopicQuotes>('/meeting-quotes', { params })
  return data
}
