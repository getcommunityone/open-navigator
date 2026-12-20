import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchArchiveOrgMeetings } from '../../api/internetArchiveMeetings'

const DEFAULT_SINCE = '2026-11-20'

function formatDate(iso: string | null): string {
  if (!iso) return 'Date not stated'
  const [y, m, d] = iso.split('-').map(Number)
  if (!y || !m || !d) return iso
  return new Date(y, m - 1, d).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

export default function ArchiveOrgMeetingsList({
  jurisdictionId,
  placeName,
  since = DEFAULT_SINCE,
}: {
  jurisdictionId: string
  placeName: string
  since?: string
}) {
  const [openPlayer, setOpenPlayer] = useState<string | null>(null)
  const q = useQuery({
    queryKey: ['internet-archive-meetings', jurisdictionId, since],
    queryFn: () => fetchArchiveOrgMeetings(jurisdictionId, { since, limit: 50 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })

  if (q.isLoading || q.isError || !q.data || q.data.meetings.length === 0) return null

  return (
    <section
      className="mt-10 rounded-xl border border-stone-200 bg-white p-6"
      data-testid="archive-org-meetings"
      aria-labelledby="archive-org-meetings-heading"
    >
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <h2 id="archive-org-meetings-heading" className="text-lg font-semibold text-stone-900">
            Recordings from archive.org ({q.data.total})
          </h2>
          <p className="mt-1 text-sm text-stone-600">
            Government meetings in {placeName} since {formatDate(since)}, from the Internet Archive Community Media collection.
          </p>
        </div>
      </div>

      <ul className="divide-y divide-stone-200">
        {q.data.meetings.map((m) => {
          const isOpen = openPlayer === m.identifier
          return (
            <li key={m.identifier} className="py-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium text-stone-600">
                    {formatDate(m.meeting_date)}
                    {m.creator ? ` · ${m.creator}` : ''}
                  </p>
                  <p className="mt-0.5 text-base font-semibold text-stone-900">
                    {m.title ?? m.identifier}
                  </p>
                  <p className="mt-1 text-xs text-stone-600">
                    {m.has_transcript
                      ? 'Transcript available.'
                      : 'No transcript captions on archive.org yet. No summary yet.'}
                  </p>
                </div>
                <div className="flex shrink-0 flex-wrap items-center gap-2 text-xs font-medium">
                  <button
                    type="button"
                    onClick={() => setOpenPlayer(isOpen ? null : m.identifier)}
                    aria-expanded={isOpen}
                    className="rounded-lg border border-teal-700 bg-teal-700 px-3 py-1.5 text-white hover:bg-teal-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
                  >
                    {isOpen ? 'Hide player' : 'Watch recording'}
                  </button>
                  {m.youtube_url && (
                    <a
                      href={m.youtube_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-stone-800 underline hover:bg-stone-50"
                    >
                      YouTube
                    </a>
                  )}
                  <a
                    href={m.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-stone-800 underline hover:bg-stone-50"
                  >
                    Source: archive.org
                  </a>
                </div>
              </div>
              {isOpen && (
                <div className="mt-3 overflow-hidden rounded-lg border border-stone-200 bg-black">
                  <iframe
                    src={m.embed_url}
                    title={m.title ?? m.identifier}
                    className="aspect-video w-full"
                    allowFullScreen
                    loading="lazy"
                  />
                </div>
              )}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
