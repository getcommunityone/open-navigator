import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, keepPreviousData } from '@tanstack/react-query'
import { fetchOpenPublicaMeetings, openPublicaMeetingPath } from '../api/openpublica'

/**
 * Open Publica meetings for one jurisdiction (#2191), newest first, each linking to its meeting page. Includes
 * recordings we analysed too (owner, 2026-12-06): those also link our own analysis. Renders nothing when there are
 * none (no placeholder rows).
 */

const PAGE = 10

function fmtDate(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(`${iso}T00:00:00`)
  return Number.isNaN(d.getTime())
    ? ''
    : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export default function OpenPublicaMeetingsSection({
  jurisdictionId,
  placeName,
}: {
  jurisdictionId: string
  placeName?: string | null
}) {
  const [page, setPage] = useState(0)
  const { data, isLoading, isError } = useQuery({
    queryKey: ['openpublica-meetings', jurisdictionId, page],
    queryFn: () => fetchOpenPublicaMeetings({ jurisdictionId, limit: PAGE, offset: page * PAGE }),
    placeholderData: keepPreviousData,
    enabled: Boolean(jurisdictionId),
  })
  const total = data?.pagination.total ?? 0
  if (isLoading || isError || total === 0) return null
  const pages = Math.ceil(total / PAGE)

  return (
    <section className="mb-8">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-xl font-bold text-gray-900">
          Meeting summaries &amp; transcripts{placeName ? ` · ${placeName}` : ''}
        </h2>
        <span className="text-sm text-gray-500">
          {total.toLocaleString()} {total === 1 ? 'meeting' : 'meetings'} from{' '}
          <a href="https://www.openpublica.com/" target="_blank" rel="noopener noreferrer" className="underline">
            Open Publica
          </a>
        </span>
      </div>
      <div className="divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white">
        {data!.items.map((m) => (
          <Link
            key={m.meeting_id}
            to={openPublicaMeetingPath(m.meeting_id)}
            className="block px-5 py-4 transition hover:bg-gray-50"
          >
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h3 className="font-semibold text-gray-900">{m.title || 'Untitled meeting'}</h3>
              <span className="text-xs text-gray-500">
                {[fmtDate(m.meeting_date), m.body_name].filter(Boolean).join(' · ')}
              </span>
            </div>
            {m.our_event_meeting_id != null && (
              <span className="mt-1 inline-block rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                Also analysed here
              </span>
            )}
            {m.summary_preview && <p className="mt-1 line-clamp-2 text-sm text-gray-600">{m.summary_preview}</p>}
            {m.topics.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {m.topics.slice(0, 4).map((t) => (
                  <span key={t.topic} className="rounded-full bg-gray-100 px-2 py-0.5 text-xs text-gray-600">
                    {t.topic}
                  </span>
                ))}
              </div>
            )}
          </Link>
        ))}
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-gray-500">
        <span>AI summaries by Open Publica; they may contain errors. The official record is authoritative.</span>
        {pages > 1 && (
          <span className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPage((p) => Math.max(0, p - 1))}
              disabled={page === 0}
              className="rounded border border-gray-300 bg-white px-2 py-1 disabled:text-gray-300"
            >
              Newer
            </button>
            <span>
              {page + 1} / {pages}
            </span>
            <button
              type="button"
              onClick={() => setPage((p) => Math.min(pages - 1, p + 1))}
              disabled={page >= pages - 1}
              className="rounded border border-gray-300 bg-white px-2 py-1 disabled:text-gray-300"
            >
              Older
            </button>
          </span>
        )}
      </div>
    </section>
  )
}
