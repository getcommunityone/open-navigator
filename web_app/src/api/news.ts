// The "In the news" block's stories (#1834): GET /api/news.
import api from '../lib/api'

export interface NewsItem {
  news_story_id: string
  /** The feed item; null for a story a person pasted (#3199). */
  news_item_id: string | null
  /** Curated topic slug matched by this story (#5009). */
  topic_slug?: string | null
  /** Optional Jev public-safety classification confidence and rationale signals (#5009). */
  topic_confidence?: number | null
  is_serious_public_safety_p?: number | null
  is_policy_or_budget_p?: number | null
  severity_score?: number | null
  title: string
  /** The headline with the topic word in <mark>; render with highlightSnippet. */
  title_marked: string
  /** The publisher's link, or a search for the headline when url_kind is 'search'. */
  url: string
  /** 'article' (the publisher's page) or 'search' (a search for the headline, never shown as the article). */
  url_kind?: string
  source?: string | null
  publisher: string | null
  /** The story's reporter/byline when available (#4984). */
  author?: string | null
  story_at: string | null
  /** 'exact', 'day' or 'about' (counted back from a relative age, #3199). */
  story_at_precision?: string | null
  state_code: string | null
  /** The county's name when a town's news holds a story about its county (#5937); null or absent for the town's own. */
  county_name?: string | null
  /** The Internet Archive's saved copy of the homepage that listed the story: a story from the place's own news site
   * found there (source 'ia_local_news', #4916). Null or absent otherwise, as for a story from the paper's own feed
   * (source 'outlet_rss', #5673). */
  archive_url?: string | null
}

export interface NewsResponse {
  items: NewsItem[]
  total: number
  checked_through: string | null
  /** #5673: when the place's own news sites were last read. Set only for one government's news; null (or absent, from
   * an older API) when unknown. */
  checked_at?: string | null
  /** #2674: whether news is tagged for this topic at all, in any place. False means 0 is "not tracked yet", not "no
   * news". Null (or absent, from an older API) when unknown. */
  topic_tracked?: boolean | null
}

export async function fetchNews(topic: string, stateCode?: string | null, city?: string | null, limit = 5): Promise<NewsResponse> {
  const params: Record<string, string | number> = { topic, limit }
  if (stateCode) params.state = stateCode
  if (stateCode && city) params.city = city
  const { data } = await api.get<NewsResponse>('/news', { params })
  return data
}

/** One place's stories and its county's, newest first (#4219, #5937). */
export async function fetchPlaceNews(jurisdictionId: string): Promise<NewsResponse> {
  const { data } = await api.get<NewsResponse>('/news', { params: { jurisdiction_id: jurisdictionId, include_county: true, limit: 50 } })
  return data
}

/** Curated topic slugs shown on the Your town Public Safety tab (#5009). */
export const PUBLIC_SAFETY_TOPIC_SLUGS = [
  'violent-crime',
  'theft-and-break-ins',
  'youth-crime',
  'police-staffing',
  'fire-and-ems',
  'guns',
  'license-plate-readers',
] as const

/** One government's public-safety news stories, newest first (#5009). Still passes the same news_gate privacy rules. */
export async function fetchPlacePublicSafetyNews(jurisdictionId: string, limit = 10): Promise<NewsResponse> {
  const { data } = await api.get<NewsResponse>('/news', {
    params: { jurisdiction_id: jurisdictionId, topics: PUBLIC_SAFETY_TOPIC_SLUGS.join(','), limit },
  })
  return data
}

/** Recent news across a state, used when a town has no directly matched stories yet. */
export async function fetchStateNews(stateCode: string, limit = 12): Promise<NewsResponse> {
  const { data } = await api.get<NewsResponse>('/news', { params: { state: stateCode, limit } })
  return data
}
