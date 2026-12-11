// News stories as search results (#1941). Pure mapping from an /api/search `news` row to the fields a StoryCard
// shows, kept out of the page so it is unit-testable. Every value is the row's own: the headline, publisher, date
// and place come from public.news_story; nothing is derived or invented.

export interface NewsSearchRow {
  title: string
  subtitle?: string
  /** The headline with the matched words in literal <mark>…</mark> (ts_headline). Plain headline when no query. */
  description?: string
  url?: string | null
  metadata?: Record<string, unknown>
}

export interface NewsCardFields {
  h: string
  /** Publisher · place, e.g. "AL.com · Tuscaloosa"; parts the row lacks are omitted. */
  juris: string
  /** "Dec 2026", or '' when the story has no date. */
  when: string
  date?: string
  url?: string
  stateCode?: string
  /** The marked headline for highlightSnippet (React-escaped segments, never dangerouslySetInnerHTML). */
  excerptText?: string
  /** True only for an http(s) link: the card then opens it in a new tab (noopener). */
  external: boolean
  /** True when the link is a search for the headline, not the article (a pasted story, #3199). */
  searchLink: boolean
}

/** Said on the card of a pasted story, whose link is a search for its headline and never the article (#3199). */
export const SEARCH_LINK_NOTE = 'opens a search for the headline'

export function newsToCardFields(result: NewsSearchRow): NewsCardFields {
  const md = result.metadata ?? {}
  const str = (v: unknown): string | undefined => (typeof v === 'string' && v.trim() && v !== 'null' ? v : undefined)
  const date = str(md.date)
  let when = ''
  if (date) {
    const d = new Date(`${date}T00:00:00`)
    if (!Number.isNaN(d.getTime())) when = d.toLocaleDateString('en-US', { month: 'short', year: 'numeric' })
  }
  const url = result.url && /^https?:\/\//i.test(result.url) ? result.url : undefined
  const place = str(md.jurisdiction) ?? str(md.state_code)
  const searchLink = md.url_kind === 'search'
  return {
    h: result.title,
    juris: [str(md.source), place, searchLink && url ? SEARCH_LINK_NOTE : undefined].filter(Boolean).join(' · '),
    when,
    date,
    url,
    stateCode: str(md.state_code),
    excerptText: result.description || undefined,
    external: Boolean(url),
    searchLink,
  }
}
