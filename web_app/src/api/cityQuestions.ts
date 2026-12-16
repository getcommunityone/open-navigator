// Ask the city (#4059): GET /api/city-questions and the two posts. Types are the generated API types.
import api from '../lib/api'
import type { components } from '../lib/api.types'

export type CityQuestionOut = components['schemas']['CityQuestionOut']
export type AskMethod = components['schemas']['AskedIn']['method']
type ReplyIn = components['schemas']['ReplyIn']
/** What the question is about: the same three fields on both posts. */
export type AskAbout = Pick<ReplyIn, 'topic' | 'jurisdiction_id' | 'question_key'>

export async function fetchCityQuestion(topic: string, stateCode: string, city: string): Promise<CityQuestionOut> {
  return (await api.get<CityQuestionOut>('/city-questions', { params: { topic, state: stateCode, city } })).data
}

export async function postAsked(about: AskAbout, method: AskMethod): Promise<void> {
  await api.post('/city-questions/asked', { ...about, method })
}

export async function postReply(about: AskAbout, reply: { reply_text: string; source_url: string | null }): Promise<boolean> {
  return (await api.post<{ stored: boolean }>('/city-questions/replies', { ...about, ...reply })).data.stored
}

/** One identity-free count of a step (#2297). A count that fails never gets in the reader's way. */
export function countAskStep(step: 'opened' | 'mailto_opened' | 'number_opened' | 'copied' | 'reply_sent', a: { topic: string; stateCode: string; jurisdictionId: string }): void {
  void api
    .post('/conversion-events', { action: 'ask_city', step, surface: 'site', topic_slug: a.topic, state_code: a.stateCode.toUpperCase(), jurisdiction_id: a.jurisdictionId })
    .catch(() => undefined)
}
