// A town's news stories (#4219, #4984, #4987): clean card layout with the publisher's direct
// favicon (falling back to a monogram badge on error; never stored or cached on our servers),
// readable headline linked to the newsroom's page, date + optional author byline, and the
// Internet Archive's saved copy (#4916).
import { useState } from 'react'
import type { NewsItem } from '../../api/news'
import { newsDate } from '../stance/NewsBlock'

function articleHost(item: NewsItem): string {
  try {
    const parsed = new URL(item.url)
    if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') return ''
    return parsed.hostname.replace(/^www\./, '')
  } catch {
    return ''
  }
}

function publisherLabel(item: NewsItem): string {
  const name = (item.publisher || '').trim()
  return name || articleHost(item)
}

function publisherMonogram(label: string): string {
  const cleaned = label.replace(/\.(com|org|net|gov|edu)$/i, '').trim()
  if (!cleaned) return '?'
  const words = cleaned.split(/[\s.-]+/).filter(Boolean)
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase()
  return (words[0][0] + words[1][0]).toUpperCase()
}

// Hosts whose /favicon.ico returns HTTP 200 with a blank/transparent 16x16 icon.
const BLANK_FAVICON_HOSTS = new Set(['roughdraftatlanta.com'])

function faviconUrl(item: NewsItem): string | null {
  if (item.url_kind === 'search') return null
  const host = articleHost(item)
  if (!host || BLANK_FAVICON_HOSTS.has(host)) return null
  return `https://${host}/favicon.ico`
}

function PublisherBadge({ item, label }: { item: NewsItem; label: string }) {
  const [failed, setFailed] = useState(false)
  const src = faviconUrl(item)

  if (src && !failed) {
    return (
      <img
        src={src}
        alt=""
        aria-hidden="true"
        width={20}
        height={20}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setFailed(true)}
        onLoad={(e) => {
          if (e.currentTarget.naturalWidth === 0) setFailed(true)
        }}
        className="h-5 w-5 shrink-0 rounded-sm object-contain"
        data-testid="news-publisher-favicon"
      />
    )
  }

  return (
    <span
      aria-hidden="true"
      className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-gray-900 text-[10px] font-bold tracking-tight text-white"
      data-testid="news-publisher-badge"
    >
      {publisherMonogram(label)}
    </span>
  )
}

export default function PlaceNewsList({ items, heading: Heading = 'h2' }: { items: NewsItem[]; heading?: 'h2' | 'h3' }) {
  return (
    <ul className="space-y-3" data-testid="place-news">
      {items.map((n) => {
        const pub = publisherLabel(n)
        const date = newsDate(n.story_at, n.story_at_precision)
        const author = (n.author || '').trim()
        const meta = [date, author ? `By ${author}` : null].filter(Boolean).join(' · ')
        return (
          <li
            key={n.news_story_id}
            className="rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition-shadow hover:shadow-md"
          >
            {pub && (
              <div className="flex items-center gap-2">
                <PublisherBadge item={n} label={pub} />
                <span className="truncate text-sm font-medium text-gray-800">{pub}</span>
              </div>
            )}

            <Heading className="mt-2 text-lg font-semibold leading-snug text-gray-900">
              {/* A pasted story can have only a search for its headline (#3199): that is never shown as the story itself. */}
              {n.url_kind === 'search' ? (
                n.title
              ) : (
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="hover:text-teal-800 hover:underline">
                  {n.title}
                </a>
              )}
            </Heading>

            <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-gray-600">
              {meta && <span data-testid="news-meta">{meta}</span>}
              {n.url_kind === 'search' && (
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="font-medium text-teal-800 hover:underline">
                  Search for this story
                </a>
              )}
              {/* A story from the place's own news site (#4916): quiet attribution link to the Internet Archive homepage snapshot. */}
              {n.archive_url && (
                <a
                  href={n.archive_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  title="Internet Archive snapshot of the homepage where this headline appeared"
                  aria-label="Archived homepage snapshot at the Internet Archive"
                  className="ml-auto text-xs text-gray-500 hover:text-teal-800 hover:underline"
                  data-testid="news-archive-link"
                >
                  Archived
                </a>
              )}
            </div>
          </li>
        )
      })}
    </ul>
  )
}
