// Local groups on a topic (#2235): GET /api/topics/{topic}/local-groups.
import api from '../lib/api'

export interface LocalGroup {
  group_id: string
  name: string
  /** City or area as DeFlock lists it; null when none. */
  area: string | null
  /** Null outside the US. */
  state_code: string | null
  /** Full state name, or the region as shown ("Canada - Ontario"). */
  state: string | null
  country: string | null
  /** The group's own link (a website or a social page). */
  website_url: string | null
  link_kind: string | null
  /** The group's own one-line description; null until its page is read (#2237). */
  description: string | null
}

/** Which place the groups are for: 'city' and 'state' narrow to the asked place; 'national' is every group. */
export type LocalGroupsScope = 'city' | 'state' | 'national'

export interface TopicLocalGroupsResponse {
  topic_slug: string
  available: boolean
  scope: LocalGroupsScope
  state_code: string | null
  state: string | null
  /** The city asked for (echoed even when the list fell back to the state). */
  city: string | null
  total: number
  groups: LocalGroup[]
  source_name: string
  source_url: string
  note: string
  last_updated: string | null
}

export async function fetchTopicLocalGroups(topic: string, stateCode?: string | null, city?: string | null): Promise<TopicLocalGroupsResponse> {
  const params: Record<string, string> = {}
  if (stateCode) {
    params.state = stateCode
    if (city) params.city = city
  }
  const { data } = await api.get<TopicLocalGroupsResponse>(`/topics/${encodeURIComponent(topic)}/local-groups`, { params })
  return data
}
