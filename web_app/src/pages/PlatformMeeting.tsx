import type { ReactNode } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ExternalLink } from 'lucide-react'
import { useParams, useSearchParams } from 'react-router-dom'
import { fetchPlatformMeeting } from '../api/meetings'
import PageSkeleton from '../components/loading/PageSkeleton'
import RecordTop from '../components/record/RecordTop'
import RecordTrail from '../components/record/RecordTrail'
import { recordDate } from '../components/record/recordText'
import { meetingEntryId } from '../lib/savedDecisions'
import { parseTimestamp } from '../lib/timestamp'
import { vimeoEmbedUrl } from '../lib/vimeoEmbed'
import { expandStateName } from '../utils/formatters'
import { townPath } from '../utils/townPaths'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import { agendaLine, platformMeetingPath, platformTitle } from '../utils/whatsNewCard'

/**
 * A meeting read from a meeting platform (#5915): its recording in Vimeo's own player, and its records.
 *
 * We have not transcribed or read it, and the page says so. `?t=` starts the recording at that second.
 */

const LINK =
  'inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-gray-300 bg-white px-3 py-1.5 text-gray-700 hover:bg-gray-50'

export default function PlatformMeeting() {
  const { platformMeetingId = '' } = useParams<{ platformMeetingId: string }>()
  const [params] = useSearchParams()
  const { data, isLoading, isError } = useQuery({
    queryKey: ['platform-meeting', platformMeetingId],
    queryFn: () => fetchPlatformMeeting(platformMeetingId),
    enabled: Boolean(platformMeetingId),
    staleTime: 10 * 60 * 1000,
    retry: false,
  })
  const title = data ? platformTitle(data) : 'Meeting'
  useDocumentTitle(title)

  if (isLoading) return <PageSkeleton what="the meeting" />
  if (isError || data === undefined) {
    return <Message>We couldn&rsquo;t load this meeting. Please try again.</Message>
  }
  if (data === null) return <Message>Meeting not found.</Message>

  const town = data.jurisdiction_place_name || data.jurisdiction || data.city || ''
  const place = [town, expandStateName(data.state_code)].filter(Boolean).join(', ')
  const embed = vimeoEmbedUrl(data.video_url, parseTimestamp(params.get('t')))
  const path = platformMeetingPath(platformMeetingId)
  const day = recordDate(data.date)
  const agenda = agendaLine(data)
  const links = [
    { url: data.agenda_url, label: 'Read the agenda' },
    { url: data.minutes_url, label: 'Read the minutes' },
    { url: data.video_url, label: embed ? 'The recording on Vimeo' : 'Watch the recording' },
  ].filter((l): l is { url: string; label: string } => /^https?:\/\//.test(l.url ?? ''))

  return (
    <div className="min-h-screen page-bg">
      <div className="mx-auto max-w-4xl px-4 pb-8 pt-3 sm:px-6 sm:pt-8">
        <RecordTrail
          items={[
            { label: 'Home', to: '/' },
            ...(data.jurisdiction_id && town
              ? [
                  { label: town, to: townPath(data.jurisdiction_id) },
                  { label: `${town} meetings`, to: townPath(data.jurisdiction_id, 'meetings') },
                ]
              : []),
            { label: 'This meeting' },
          ]}
        />
        <RecordTop
          title={title}
          town={{ label: place, id: data.jurisdiction_id, name: town, stateCode: data.state_code }}
          meeting={day ? { label: day, to: null } : null}
          save={{ id: meetingEntryId(path), headline: title, place, date: data.date ?? null }}
          path={path}
        >
          {embed && (
            <div className="mb-4 w-full overflow-hidden rounded-lg bg-black" style={{ aspectRatio: '16 / 9' }}>
              <iframe
                src={embed}
                title={`Recording: ${title}`}
                className="h-full w-full border-0"
                allow="autoplay; fullscreen; picture-in-picture"
                allowFullScreen
              />
            </div>
          )}
          {agenda && <p className="m-0 mb-3 text-base text-stone-800">{agenda}</p>}
          <p className="m-0 mb-3 text-sm text-stone-700" data-testid="not-read">
            We haven&rsquo;t read or transcribed this meeting yet, so there is no summary.
          </p>
          <div className="flex flex-wrap gap-2 text-sm">
            {links.map((l) => (
              <a key={l.label} href={l.url} target="_blank" rel="noopener noreferrer" className={LINK}>
                {l.label}
                <ExternalLink size={14} aria-hidden="true" />
              </a>
            ))}
          </div>
        </RecordTop>
      </div>
    </div>
  )
}

function Message({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto max-w-4xl px-4 py-12">
      <div className="rounded-lg border border-gray-200 bg-white p-12 text-center text-gray-600">{children}</div>
    </div>
  )
}
