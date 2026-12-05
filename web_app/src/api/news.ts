// The "In the news" block's stories (#1834): GET /api/news.
import api from '../lib/api'

export interface NewsItem {
  news_item_id: string
  title: string
  /** The headline with the topic word in <mark>; render with highlightSnippet. */
  title_marked: string
  /** The publisher's link. */
  url: string
  publisher: string | null
  story_at: string | null
  state_code: string | null
}

export interface NewsResponse {
  items: NewsItem[]
  total: number
  checked_through: string | null
}

export async function fetchNews(topic: string, stateCode?: string | null, city?: string | null, limit = 5): Promise<NewsResponse> {
  const params: Record<string, string | number> = { topic, limit }
  if (stateCode) params.state = stateCode
  if (stateCode && city) params.city = city
  const { data } = await api.get<NewsResponse>('/news', { params })
  return data
}
