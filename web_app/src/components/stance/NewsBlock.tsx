import { highlightSnippet } from '../../lib/highlight'
import type { NewsItem } from '../../api/news'
import { useNews } from '../../hooks/useNews'
import './storyCharts.css'

/** At most this many stories are listed. */
export const NEWS_MAX = 5

interface Props {
  topic: string
  stateCode?: string | null
  city?: string | null
  /** The scope label in effect ("National", "Alabama", "Tuscaloosa"). */
  scopeLabel: string
}

/**
 * Formats an ISO timestamp for news cards. Stories from the last 7 days read as relative time ("3 hours ago",
 * "2 days ago"); older stories read "Dec 1, 2026" in UTC. A date counted back from a relative age or homepage capture
 * (precision 'about', #3199, #4916) prefixes "about ".
 */
export function newsDate(
  iso: string | null | undefined,
  precision?: string | null,
  now: Date = new Date(),
): string | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return null
  const ageMs = now.getTime() - d.getTime()
  const weekMs = 7 * 24 * 60 * 60 * 1000
  let label: string
  if (ageMs >= 0 && ageMs < weekMs) {
    const minutes = Math.floor(ageMs / 60_000)
    const hours = Math.floor(ageMs / 3_600_000)
    const days = Math.floor(ageMs / 86_400_000)
    if (days >= 1) {
      label = days === 1 ? '1 day ago' : `${days} days ago`
    } else if (hours >= 1) {
      label = hours === 1 ? '1 hour ago' : `${hours} hours ago`
    } else if (minutes >= 1) {
      label = minutes === 1 ? '1 minute ago' : `${minutes} minutes ago`
    } else {
      label = 'just now'
    }
  } else {
    label = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' })
  }
  return precision === 'about' ? `about ${label}` : label
}

interface ViewProps {
  scopeLabel: string
  status: 'loading' | 'error' | 'ready'
  items: NewsItem[]
}

/** The block's markup, apart from the fetch: loading, failed, empty and listed. */
export function NewsBlockView({ scopeLabel, status, items }: ViewProps) {
  const title = <p className="sc-h">In the news · {scopeLabel}</p>
  // A phone's screen fit sets detail aside before it zooms the figure: this block is one of those extras (#1359).
  const wrap = (body: React.ReactNode) => (
    <div id="news" className="sc-block news-block" data-fit-extra="" data-testid="news-block">
      {title}
      {body}
    </div>
  )
  if (status === 'loading') {
    return wrap(<p className="sc-note" role="status">Loading news…</p>)
  }
  if (status === 'error') {
    return wrap(<p className="sc-note" role="status">News could not be loaded right now.</p>)
  }
  const shown = items.slice(0, NEWS_MAX)
  if (shown.length === 0) {
    return wrap(<p className="sc-note" role="status">No local-government news found for {scopeLabel} yet.</p>)
  }
  return wrap(
    <ul className="news-list">
      {shown.map((n) => {
        const when = newsDate(n.story_at, n.story_at_precision)
        // #3199: a pasted story has no article link yet, only a search for its headline. The headline is plain text and
        // the search is its own, labelled link, so it is never presented as the article.
        if (n.url_kind === 'search') {
          return (
            <li key={n.news_story_id}>
              <span className="news-meta">{[n.publisher, when].filter(Boolean).join(' · ')}</span>
              <span className="news-link">{highlightSnippet(n.title_marked)}</span>{' '}
              <a className="news-search" href={n.url} target="_blank" rel="noopener noreferrer">
                Search for this story ↗
              </a>
            </li>
          )
        }
        return (
          <li key={n.news_story_id}>
            <span className="news-meta">{[n.publisher, when].filter(Boolean).join(' · ')}</span>
            <a className="news-link" href={n.url} target="_blank" rel="noopener noreferrer">
              {highlightSnippet(n.title_marked)}
            </a>
          </li>
        )
      })}
    </ul>,
  )
}

/**
 * In the news (#1834): local-government news headlines for a topic and place, each from a publisher, with the topic's
 * word marked. Served only after Jev's screen, the topic-word test and the private-name gate (api/routes/news.py).
 */
export default function NewsBlock({ topic, stateCode, city, scopeLabel }: Props) {
  const q = useNews(topic, stateCode, city, NEWS_MAX)
  const status = q.isLoading ? 'loading' : q.isError || !q.data ? 'error' : 'ready'
  return <NewsBlockView scopeLabel={scopeLabel} status={status} items={q.data?.items ?? []} />
}
