// What the checked Claude meeting reads found on a topic's questions (#3077): GET /api/topics/{topic}/question-readings.
// Counties of a state with `state`, else states. Never Jev (#3044). Nothing here is made up: an empty answer means none read.
import type { components } from '../lib/api.types'
import api from '../lib/api'

export type TopicQuestionReadings = components['schemas']['TopicQuestionReadings']
export type ReadArea = components['schemas']['ReadArea']
export type ReadCounts = components['schemas']['ReadCounts']
export type ReadQuote = components['schemas']['ReadQuote']

/** `question`: a slug of the topic, or `all`; absent, the API picks the question the public took sides on most here. */
export async function fetchQuestionReadings(topic: string, o: { state?: string | null; question?: string | null } = {}): Promise<TopicQuestionReadings> {
  const params: Record<string, string> = {}
  if (o.state) params.state = o.state
  if (o.question) params.question = o.question
  const res = await api.get<TopicQuestionReadings>(`/topics/${encodeURIComponent(topic)}/question-readings`, { params })
  return res.data
}
