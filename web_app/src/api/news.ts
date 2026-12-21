// The "In the news" block's stories (#1834): GET /api/news.
import api from '../lib/api'

export interface NewsItem {
  news_story_id: string
  /** The feed item; null for a story a person pasted (#3199). */
  news_item_id: string | null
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
  /** The Internet Archive's saved copy of the homepage that listed the story: a story from the place's own news site
   * (source 'ia_local_news', #4916). Null or absent otherwise. */
  archive_url?: string | null
}

export interface NewsResponse {
  items: NewsItem[]
  total: number
  checked_through: string | null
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

/** One government's stories, by its id, newest first (#4219). */
export async function fetchPlaceNews(jurisdictionId: string): Promise<NewsResponse> {
  const { data } = await api.get<NewsResponse>('/news', { params: { jurisdiction_id: jurisdictionId, limit: 50 } })
  return data
}

/** Recent news across a state, used when a town has no directly matched stories yet. */
export async function fetchStateNews(stateCode: string, limit = 12): Promise<NewsResponse> {
  const { data } = await api.get<NewsResponse>('/news', { params: { state: stateCode, limit } })
  return data
}
