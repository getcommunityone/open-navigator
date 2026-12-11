/** Admin news refresh client (#3199): a person pastes Google News results; we preview and save the stories. */
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export interface PasteTopic {
  slug: string
  name: string
}

export interface PasteRequest {
  topic_slug: string
  state_code: string
  query: string
  text: string
}

export interface PastePreviewStory {
  position: number
  publisher: string | null
  title: string
  snippet: string | null
  /** The age line as pasted ("3 weeks ago", "Dec 3, 2025"). */
  age_text: string | null
  story_at: string | null
  /** 'about' for a relative age, 'day' for a printed date; null when the paste had no date. */
  story_at_precision: string | null
  jurisdiction_id: string | null
  jurisdiction_name: string | null
  /** The words that matched the place, as written. */
  place_match: string | null
  /** 'title' or 'snippet'. */
  place_field: string | null
  match_text: string | null
  /** A search for the exact headline; never the article itself. */
  url: string
  url_kind: string
  /** Already saved under this topic (same publisher and headline). */
  duplicate: boolean
  notes: string[]
}

export interface PastePreview {
  topic_slug: string
  state_code: string
  query: string
  search_url: string
  stories: PastePreviewStory[]
  skipped_lines: string[]
}

export interface PasteSaveResult {
  paste_id: number
  saved: number
  duplicates: number
  not_in_paste: number
}

const BASE = '/admin/news-paste'

export async function fetchPasteTopics(): Promise<PasteTopic[]> {
  return withSpan('admin.news-paste.topics', async () => (await api.get<{ topics: PasteTopic[] }>(`${BASE}/topics`)).data.topics)
}

export async function previewPaste(body: PasteRequest): Promise<PastePreview> {
  return withSpan('admin.news-paste.preview', async () => (await api.post<PastePreview>(`${BASE}/preview`, body)).data)
}

export async function savePaste(
  body: PasteRequest,
  stories: Pick<PastePreviewStory, 'title' | 'publisher'>[],
): Promise<PasteSaveResult> {
  return withSpan(
    'admin.news-paste.save',
    async () =>
      (await api.post<PasteSaveResult>(`${BASE}/save`, { ...body, stories: stories.map(({ title, publisher }) => ({ title, publisher })) })).data,
  )
}
