// API client for the flat decision browse list (GET /api/decisions). Returns the
// SAME card shape as /api/lenses (Contested-lens cards), so the Topics /
// Questions / States browse pages and search can all render the shared StoryCard.
import api from '../lib/api'
import type { ApiCard } from '../components/StoryLenses'
import type { components } from '../lib/api.types'

export type DecisionSort = 'contested' | 'recent' | 'interesting'

export interface DecisionListParams {
  /** civicsearch topic id(s) — fuzzy text match against decision search_tsv.
   *  Multiple ids are OR'd server-side (decisions matching ANY topic). */
  topicIds?: number[]
  /** EveryOrg cause slug — keyword match against decision text (cause -> decision). */
  causeId?: string
  /** policy-question id — exact link via question_instance. */
  questionId?: string
  /** With questionId: the question's outcome family (approved | denied |
   *  moratorium | deferred | other), #499. */
  outcome?: string
  /** Meeting id — drill into a single meeting's decisions. */
  meetingId?: number
  /** One government, by its exact id; `state` and `city` are then ignored (#5595). */
  jurisdictionId?: string
  /** One topic of the short list, as `fetchDecisionTopics` names them (#5595). */
  topic?: string
  /** 2-letter state code or full state name. */
  state?: string
  city?: string
  /** Free-text filter over decision title/summary/theme/jurisdiction. */
  q?: string
  sort?: DecisionSort
  limit?: number
  offset?: number
}

export interface DecisionListResponse {
  items: ApiCard[]
  pagination: { total: number; limit: number; offset: number }
}

export type PlaceDecisionTopics = components['schemas']['PlaceDecisionTopicsResponse']

/** How many of one government's decisions belong to each topic (GET /api/places/{id}/decision-topics, #5595). */
export async function fetchDecisionTopics(jurisdictionId: string): Promise<PlaceDecisionTopics> {
  return (await api.get<PlaceDecisionTopics>(`/places/${encodeURIComponent(jurisdictionId)}/decision-topics`)).data
}

/** Fetch a page of decision cards, filtered/sorted server-side. Empty `items`
 *  (with total 0) is an honest "no decisions match" — never fabricated. */
export async function fetchDecisions(params: DecisionListParams = {}): Promise<DecisionListResponse> {
  const res = await api.get<DecisionListResponse>('/decisions', {
    params: {
      topic_id: params.topicIds,
      cause_id: params.causeId,
      question_id: params.questionId,
      outcome: params.questionId ? params.outcome : undefined,
      meeting_id: params.meetingId,
      jurisdiction_id: params.jurisdictionId,
      topic: params.topic,
      state: params.state,
      city: params.city,
      q: params.q,
      sort: params.sort,
      limit: params.limit,
      offset: params.offset,
    },
  })
  return res.data
}
