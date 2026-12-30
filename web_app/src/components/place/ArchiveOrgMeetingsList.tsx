// The town's recordings on archive.org whose words we don't have yet (#4889, #5700). A recording whose words we have is in the
// town's own meeting list, so no meeting is on the page twice. A title opens our page for the recording, which plays it.
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchArchiveOrgMeetings, type ArchiveOrgMeeting } from '../../api/internetArchiveMeetings'
import { meetingPageHref } from '../../lib/meetingHref'
import { badgeDateParts } from '../../utils/badgeDate'
import DateBadge from '../DateBadge'

const DEFAULT_SINCE = '2026-11-20'

function formatDate(iso: string | null): string {
  if (!iso) return 'Date not stated'
  const [y, m, d] = iso.split('-').map(Number)
  if (!y || !m || !d) return iso
  return new Date(y, m - 1, d).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export function ArchiveOrgRow({ meeting: m }: { meeting: ArchiveOrgMeeting }) {
  const name = m.title ?? 'Meeting recording'
  const href = meetingPageHref({ videoId: `ia:${m.identifier}` })
  const facts = [badgeDateParts(m.meeting_date) ? null : formatDate(m.meeting_date), m.creator].filter(Boolean).join(' · ')
  return (
    <li className="flex gap-3 py-4 sm:gap-4">
      <DateBadge date={m.meeting_date} />
      <div className="min-w-0 flex-1">
        {facts && <p className="text-xs font-medium text-stone-600">{facts}</p>}
        <p className="text-base font-semibold text-stone-900">
          {href ? (
            <Link to={href} className="inline-flex min-h-[44px] items-center text-teal-900 hover:underline sm:min-h-0">
              {name}
            </Link>
          ) : (
            name
          )}
        </p>
        <a
          href={m.source_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-[44px] items-center text-sm text-stone-700 underline underline-offset-2 hover:text-stone-900 sm:min-h-0"
        >
          Source: archive.org
        </a>
      </div>
    </li>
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
  const { data } = useQuery({
    queryKey: ['internet-archive-meetings', jurisdictionId, since],
    queryFn: () => fetchArchiveOrgMeetings(jurisdictionId, { since, limit: 50 }),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  if (!data || data.meetings.length === 0) return null

  return (
    <section
      className="mt-10 rounded-xl border border-stone-200 bg-white p-6"
      data-testid="archive-org-meetings"
      aria-labelledby="archive-org-meetings-heading"
    >
      <h2 id="archive-org-meetings-heading" className="text-lg font-semibold text-stone-900">
        More meeting recordings from {placeName} ({data.total.toLocaleString('en-US')})
      </h2>
      <p className="mt-1 text-sm text-stone-600">
        On archive.org since {formatDate(since)}. You can watch them here; we don’t have their transcripts yet.
      </p>
      <ul className="mt-2 divide-y divide-stone-200">
        {data.meetings.map((m) => (
          <ArchiveOrgRow key={m.identifier} meeting={m} />
        ))}
      </ul>
    </section>
  )
}
