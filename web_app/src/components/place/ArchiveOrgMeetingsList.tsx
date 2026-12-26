import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchArchiveOrgMeetings, fetchArchiveOrgTranscript } from '../../api/internetArchiveMeetings'
import DateBadge from '../DateBadge'
import { badgeDateParts } from '../../utils/badgeDate'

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

function formatClock(sec: number): string {
  const s = Math.max(0, Math.floor(sec))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const r = s % 60
  return h > 0 ? `${h}:${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}` : `${m}:${String(r).padStart(2, '0')}`
}

const TRANSCRIPT_PAGE_SIZE = 15

function TranscriptPanel({ identifier, youtubeUrl }: { identifier: string; youtubeUrl: string | null }) {
  const [page, setPage] = useState(0)
  const t = useQuery({
    queryKey: ['internet-archive-transcript', identifier],
    queryFn: () => fetchArchiveOrgTranscript(identifier),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  if (t.isLoading) return <p className="mt-3 text-xs text-stone-600">Loading transcript…</p>
  if (t.isError || !t.data) return <p className="mt-3 text-xs text-stone-600">Could not load transcript right now.</p>

  const totalPages = Math.max(1, Math.ceil(t.data.segments.length / TRANSCRIPT_PAGE_SIZE))
  const currentPage = Math.min(page, totalPages - 1)
  const start = currentPage * TRANSCRIPT_PAGE_SIZE
  const visible = t.data.segments.slice(start, start + TRANSCRIPT_PAGE_SIZE)

  return (
    <div
      className="mt-3 rounded-lg border border-stone-200 bg-stone-50 p-3 text-xs text-stone-800"
      data-testid="archive-org-transcript"
    >
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="font-medium text-stone-600">
          {t.data.segment_count.toLocaleString('en-US')} segments · source: {t.data.source}
        </p>
        {totalPages > 1 && (
          <span className="text-stone-600">
            Showing {start + 1}–{start + visible.length}
          </span>
        )}
      </div>
      <ul className="space-y-1.5">
        {visible.map((seg, i) => {
          const ts = formatClock(seg.start)
          const href = youtubeUrl ? `${youtubeUrl}&t=${Math.floor(seg.start)}s` : null
          return (
            <li key={`${seg.start}-${i}`} className="flex gap-2">
              {href ? (
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="shrink-0 font-mono text-teal-800 underline"
                >
                  {ts}
                </a>
              ) : (
                <span className="shrink-0 font-mono text-stone-600">{ts}</span>
              )}
              <span>{seg.text}</span>
            </li>
          )
        })}
      </ul>
      {totalPages > 1 && (
        <nav className="mt-3 flex items-center justify-between gap-2 border-t border-stone-200 pt-2" aria-label="Transcript pages">
          <button
            type="button"
            onClick={() => setPage((p) => Math.max(0, p - 1))}
            disabled={currentPage === 0}
            className="rounded-full border border-stone-300 bg-white px-2.5 py-0.5 font-semibold text-stone-800 hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40"
          >
            ← Prev
          </button>
          <span className="text-stone-600">
            Page {currentPage + 1} of {totalPages}
          </span>
          <button
            type="button"
            onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
            disabled={currentPage >= totalPages - 1}
            className="rounded-full border border-stone-300 bg-white px-2.5 py-0.5 font-semibold text-stone-800 hover:bg-stone-100 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Next →
          </button>
        </nav>
      )}
    </div>
  )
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
  const [openTranscript, setOpenTranscript] = useState<string | null>(null)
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
          const isTxOpen = openTranscript === m.identifier
          return (
            <li key={m.identifier} className="py-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <DateBadge date={m.meeting_date} />
                <div className="min-w-0 flex-1">
                  {(!badgeDateParts(m.meeting_date) || m.creator) && (
                    <p className="text-xs font-medium text-stone-600">
                      {[badgeDateParts(m.meeting_date) ? null : formatDate(m.meeting_date), m.creator].filter(Boolean).join(' · ')}
                    </p>
                  )}
                  <p className="mt-0.5 text-base font-semibold text-stone-900">
                    {m.title ?? m.identifier}
                  </p>
                  <p className="mt-1 text-xs text-stone-600">
                    {m.has_transcript
                      ? `Transcript available (${m.transcript_segment_count.toLocaleString('en-US')} segments).`
                      : 'No transcript available yet. No summary yet.'}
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
                  {m.has_transcript && (
                    <button
                      type="button"
                      onClick={() => setOpenTranscript(isTxOpen ? null : m.identifier)}
                      aria-expanded={isTxOpen}
                      className="rounded-lg border border-teal-700 bg-white px-3 py-1.5 text-teal-800 hover:bg-teal-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700"
                    >
                      {isTxOpen ? 'Hide transcript' : 'Read transcript'}
                    </button>
                  )}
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
              {isTxOpen && <TranscriptPanel identifier={m.identifier} youtubeUrl={m.youtube_url} />}
            </li>
          )
        })}
      </ul>
    </section>
  )
}
