// A town's news stories (#4219, #4984, #4987, #5009): clean card layout with the publisher's direct
// favicon (falling back to a monogram badge on error; never stored or cached on our servers),
// readable headline linked to our own story page (/news/:id, #5294), which holds the source links, date + optional author byline, the
// Internet Archive's saved copy (#4916), and optional topic badge (with icon) + AI illustration (#5009).
import { useState } from 'react'
import { Camera, Flame, Shield, ShieldAlert, type LucideIcon } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { NewsItem } from '../../api/news'
import { topicPicture } from '../../utils/storyPictures'
import StoryPicture, { PictureNote } from '../StoryPicture'
import { newsDate } from '../stance/NewsBlock'

const TOPIC_LABELS: Record<string, string> = {
  'violent-crime': 'Violent crime',
  'theft-and-break-ins': 'Theft and break-ins',
  'youth-crime': 'Youth crime',
  'police-staffing': 'Police staffing',
  'fire-and-ems': 'Fire and EMS',
  guns: 'Guns',
  'license-plate-readers': 'License plate readers',
}

const TOPIC_ICONS: Record<string, LucideIcon> = {
  'violent-crime': ShieldAlert,
  'theft-and-break-ins': ShieldAlert,
  'youth-crime': ShieldAlert,
  'police-staffing': Shield,
  'fire-and-ems': Flame,
  guns: ShieldAlert,
  'license-plate-readers': Camera,
}

/** Human-readable label for a curated topic slug. */
export function newsTopicLabel(slug: string): string {
  return TOPIC_LABELS[slug] ?? slug.replace(/-/g, ' ').replace(/^./, (c) => c.toUpperCase())
}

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

export default function PlaceNewsList({
  items,
  heading: Heading = 'h2',
  showTopic = false,
  showPicture = false,
}: {
  items: NewsItem[]
  heading?: 'h2' | 'h3'
  /** Show the curated topic slug as a labelled badge with an icon (#5009). */
  showTopic?: boolean
  /** Show the topic's StoryPicture thumbnail and the required CC0/AI credit (#5009). */
  showPicture?: boolean
}) {
  return (
    <div>
      <ul className="space-y-3" data-testid="place-news">
        {items.map((n) => {
          const pub = publisherLabel(n)
          const date = newsDate(n.story_at, n.story_at_precision)
          const author = (n.author || '').trim()
          const meta = [date, author ? `By ${author}` : null].filter(Boolean).join(' · ')
          const slug = n.topic_slug ?? null
          const label = slug ? newsTopicLabel(slug) : null
          const Icon = slug ? (TOPIC_ICONS[slug] ?? Shield) : null
          const picture = showPicture ? topicPicture({ query_id: slug, name: label ?? n.title }) : null
          return (
            <li
              key={n.news_story_id}
              className="flex gap-4 rounded-xl border border-gray-200 bg-white p-4 shadow-sm transition-shadow hover:shadow-md"
            >
              {picture && (
                <div className="w-24 shrink-0 sm:w-28">
                  <StoryPicture name={picture} sizes="112px" className="w-full rounded-md" />
                </div>
              )}
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  {showTopic && label && Icon && (
                    <span
                      className="inline-flex items-center gap-1 rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-900"
                      data-testid="news-topic-badge"
                    >
                      <Icon aria-hidden="true" size={12} strokeWidth={2.25} />
                      {label}
                    </span>
                  )}
                  {pub && (
                    <div className="flex min-w-0 items-center gap-2">
                      <PublisherBadge item={n} label={pub} />
                      <span className="truncate text-sm font-medium text-gray-800">{pub}</span>
                    </div>
                  )}
                  {/* A town's news holds its county's stories too (#5937): the name says which government it is about. */}
                  {n.county_name && (
                    <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-semibold text-gray-800" data-testid="news-county">
                      {n.county_name}
                    </span>
                  )}
                </div>

                <Heading className="mt-2 text-lg font-semibold leading-snug text-gray-900">
                  <Link to={`/news/${n.news_story_id}`} className="hover:text-teal-800 hover:underline">
                    {n.title}
                  </Link>
                </Heading>

                <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-gray-600">
                  {meta && <span data-testid="news-meta">{meta}</span>}
                  {/* A pasted story can have only a search for its headline (#3199): it is labelled as a search. */}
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
              </div>
            </li>
          )
        })}
      </ul>
      {showPicture && items.length > 0 && <PictureNote className="mt-2" />}
    </div>
  )
}
