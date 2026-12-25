import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { ArrowLeftIcon, ArrowTopRightOnSquareIcon, ArchiveBoxIcon, NewspaperIcon } from '@heroicons/react/24/outline'
import api from '../lib/api'
import PageSkeleton from '../components/loading/PageSkeleton'
import NeutralLineNote from '../components/NeutralLineNote'

interface NewsCitation {
  label: string
  url: string
  kind: 'source' | 'archive' | string
}

interface NewsDetailData {
  news_story_id: string
  news_item_id: string | null
  title: string
  url: string
  url_kind: string
  archive_url: string | null
  publisher: string | null
  author: string | null
  source: string | null
  story_at: string | null
  story_at_precision: string | null
  state_code: string | null
  jurisdiction_id: string | null
  jurisdiction_name: string | null
  topic_slug: string | null
  summary: string | null
  citations: NewsCitation[]
}

// The saved copy is of the publisher's homepage where the headline appeared, not of the article (#4916, #5294).
const ARCHIVE_LABEL = 'Saved homepage at the Internet Archive'

function formatDate(iso: string | null): string | null {
  if (!iso) return null
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' })
}

export default function NewsDetail() {
  const { newsStoryId } = useParams<{ newsStoryId: string }>()
  const navigate = useNavigate()
  const [story, setStory] = useState<NewsDetailData | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    if (!newsStoryId) {
      setError('No news story ID provided.')
      setIsLoading(false)
      return
    }
    setIsLoading(true)
    setError(null)
    api
      .get<NewsDetailData>(`/news/${encodeURIComponent(newsStoryId)}`)
      .then((res) => {
        if (!cancelled) {
          setStory(res.data)
          setIsLoading(false)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err?.response?.data?.detail || err?.message || 'Unable to load this news story.')
          setIsLoading(false)
        }
      })
    return () => {
      cancelled = true
    }
  }, [newsStoryId])

  if (isLoading) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-8">
        <PageSkeleton what="the news story" />
      </div>
    )
  }

  if (error || !story) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-8">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900 mb-6"
        >
          <ArrowLeftIcon className="h-4 w-4" aria-hidden="true" />
          Back
        </button>
        <div className="rounded-lg border border-gray-200 bg-white p-6">
          <h1 className="text-xl font-semibold text-gray-900 mb-2">News story not available</h1>
          <p className="text-gray-600">{error || 'We could not find this news story.'}</p>
        </div>
      </div>
    )
  }

  const publishedDate = formatDate(story.story_at)
  const place = story.jurisdiction_name || story.state_code || null
  const metaParts = [story.publisher, story.author, publishedDate, place].filter(Boolean)
  const isSearchLink = story.url_kind === 'search'
  const sourceLinkHint = isSearchLink ? 'Use the search link above to find the article.' : 'Use the source link above to read the article.'

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <button
        type="button"
        onClick={() => navigate(-1)}
        className="inline-flex items-center gap-2 text-sm text-gray-600 hover:text-gray-900 mb-6"
      >
        <ArrowLeftIcon className="h-4 w-4" aria-hidden="true" />
        Back to results
      </button>

      <article className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2 text-xs font-semibold tracking-wide text-primary-700 mb-2">
          <NewspaperIcon className="h-4 w-4" aria-hidden="true" />
          <span>News item</span>
        </div>

        <h1 className="text-2xl font-bold text-gray-900 leading-snug mb-3">{story.title}</h1>

        {metaParts.length > 0 && (
          <p className="text-sm text-gray-600 mb-6">{metaParts.join(' • ')}</p>
        )}

        <div className="flex flex-wrap gap-3 mb-8">
          <a
            href={story.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-primary-600 px-4 py-2 text-sm font-semibold text-white hover:bg-primary-700 transition-colors"
          >
            <ArrowTopRightOnSquareIcon className="h-4 w-4" aria-hidden="true" />
            {isSearchLink ? 'Search for headline' : 'Read original source'}
          </a>

          {story.archive_url && (
            <a
              href={story.archive_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-gray-300 bg-white px-4 py-2 text-sm font-semibold text-gray-800 hover:bg-gray-50 transition-colors"
            >
              <ArchiveBoxIcon className="h-4 w-4" aria-hidden="true" />
              {ARCHIVE_LABEL}
            </a>
          )}
        </div>

        <section className="mb-6">
          <h2 className="text-base font-semibold text-gray-900 mb-2">Summary</h2>
          {story.summary ? (
            <p className="text-sm text-gray-700 leading-relaxed whitespace-pre-line">{story.summary}</p>
          ) : (
            <p className="text-sm text-gray-600">
              No summary is on file for this news item yet. {sourceLinkHint}
            </p>
          )}
        </section>

        <section className="border-t border-gray-200 pt-5">
          <h2 className="text-base font-semibold text-gray-900 mb-3">Citations &amp; sources</h2>
          {story.citations.length > 0 ? (
            <ul className="space-y-2 text-sm">
              {story.citations.map((c, idx) => (
                <li key={`${c.kind}-${idx}`} className="flex flex-col sm:flex-row sm:items-baseline gap-1 sm:gap-2">
                  <span className="font-medium text-gray-800">{c.kind === 'archive' ? ARCHIVE_LABEL : c.label}:</span>
                  <a
                    href={c.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-primary-700 hover:underline break-all"
                  >
                    {c.url}
                  </a>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-600">No external citations recorded for this item.</p>
          )}
        </section>

        <div className="mt-6">
          <NeutralLineNote />
        </div>
      </article>
    </div>
  )
}
