import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { BuildingLibraryIcon, ChatBubbleBottomCenterTextIcon } from '@heroicons/react/24/outline'
import api from '../../lib/api'
import { excerptAroundMark, highlightSnippet } from '../../lib/highlight'
import PanelSkeleton from '../loading/PanelSkeleton'
import {
  billPath,
  meetingLinkTarget,
  sourceLabel,
  type BillMeeting,
  type BillMeetingsResponse,
  type MeetingBillsResponse,
} from '../../utils/meetingBillLinks'

function Quote({ text }: { text: string }) {
  return (
    <blockquote className="mt-1.5 border-l-2 border-[#cfe0db] pl-3 text-sm leading-relaxed text-gray-700">
      {highlightSnippet(excerptAroundMark(text, 260))}
    </blockquote>
  )
}

function SourceLink({ m }: { m: Pick<BillMeeting, 'event_meeting_id' | 'start_seconds' | 'url' | 'match_method'> }) {
  const target = meetingLinkTarget(m)
  const label = sourceLabel(m)
  const cls = 'inline-flex min-h-[44px] items-center sm:min-h-0 text-xs font-medium text-[#1d6b5f] hover:text-[#155448] hover:underline'
  return target.internal ? (
    <Link to={target.href} className={cls}>
      {label} →
    </Link>
  ) : (
    <a href={target.href} target="_blank" rel="noopener noreferrer" className={cls}>
      {label} ↗
    </a>
  )
}

/**
 * "Bills mentioned" (#1072): the state bills a meeting's records name by number, each with the verbatim words and a
 * link to the bill page. `endpoint` is `/meeting/{event_meeting_id}/bills` (meeting page: recording, agenda, minutes)
 * or `/meetings/{video_id}/bills` (decision page: the recording).
 */
export function BillsMentioned({
  endpoint,
  title = 'Bills mentioned',
  showEmpty = false,
}: {
  endpoint: string
  title?: string
  showEmpty?: boolean
}) {
  const { data, isLoading, isError } = useQuery<MeetingBillsResponse>({
    queryKey: ['meeting-bills', endpoint],
    queryFn: async () => (await api.get(endpoint)).data,
    staleTime: 5 * 60_000,
  })
  if (isLoading) return null
  const bills = data?.bills ?? []
  if (bills.length === 0 && !showEmpty) return null

  return (
    <section className="bg-white rounded-lg shadow-sm p-6 mb-6" data-testid="bills-mentioned">
      <h2 className="text-lg font-bold text-gray-900 mb-1 flex items-center gap-2">
        <BuildingLibraryIcon className="h-5 w-5 text-[#1d6b5f]" />
        {title}
        {bills.length > 0 && <span className="text-sm font-normal text-gray-500">({bills.length})</span>}
      </h2>
      <p className="mb-4 text-xs text-gray-500">State bills named by number in this meeting's records.</p>
      {isError || data?.available === false ? (
        <p className="text-sm text-gray-500">Bill links aren't available right now.</p>
      ) : bills.length === 0 ? (
        <p className="text-sm text-gray-500">No state bill was named by number in this meeting's records.</p>
      ) : (
        <ul className="divide-y divide-gray-100">
          {bills.map((b) => (
            <li key={b.meeting_bill_link_id} className="py-3 first:pt-0 last:pb-0">
              <Link
                to={billPath(b.bill_uid)}
                className="flex min-h-[44px] flex-wrap content-center items-baseline gap-x-2 text-sm font-semibold text-gray-900 hover:text-[#1d6b5f] sm:min-h-0"
              >
                <span className="rounded bg-blue-50 px-1.5 py-0.5 text-blue-800">
                  {b.state_code} {b.identifier}
                </span>
                {b.bill_title && <span className="min-w-0 flex-1 font-normal text-gray-700 line-clamp-2">{b.bill_title}</span>}
              </Link>
              <Quote text={b.match_text} />
              <div className="mt-1">
                <SourceLink m={{ event_meeting_id: null, start_seconds: b.start_seconds, url: b.url, match_method: b.match_method }} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

/** "Discussed at meetings" (#1072): the meetings that named this bill by number, newest first, with place, date and quote. */
export function DiscussedAtMeetings({ billUid }: { billUid: string }) {
  const { data, isLoading, isError } = useQuery<BillMeetingsResponse>({
    queryKey: ['bill-meetings', billUid],
    queryFn: async () => (await api.get(`/bills/${encodeURIComponent(billUid)}/meetings`)).data,
    enabled: /^[0-9a-f]{32}$/.test(billUid),
    staleTime: 5 * 60_000,
  })
  const meetings = data?.meetings ?? []
  if (!/^[0-9a-f]{32}$/.test(billUid)) return null

  return (
    <section className="bg-white rounded-lg shadow-sm p-6 mb-6" data-testid="discussed-at-meetings">
      <h2 className="text-lg font-bold text-gray-900 mb-1 flex items-center gap-2">
        <ChatBubbleBottomCenterTextIcon className="h-5 w-5 text-[#1d6b5f]" />
        Discussed at meetings
        {data && data.total > 0 && <span className="text-sm font-normal text-gray-500">({data.total})</span>}
      </h2>
      <p className="mb-4 text-xs text-gray-500">Local meetings whose records name this bill by number, newest first.</p>
      {isLoading ? (
        <PanelSkeleton what="the meetings" minHeight={64} lines={2} />
      ) : isError || data?.available === false ? (
        <p className="text-sm text-gray-500">Meeting links aren't available right now.</p>
      ) : meetings.length === 0 ? (
        <p className="text-sm text-gray-500">No recorded meeting has named this bill yet.</p>
      ) : (
        <>
          <ul className="divide-y divide-gray-100">
            {meetings.map((m) => (
              <li key={m.meeting_bill_link_id} className="py-3 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-baseline gap-x-2 text-sm">
                  <span className="font-semibold text-gray-900">
                    {[m.jurisdiction_name, m.state_code].filter(Boolean).join(', ')}
                  </span>
                  <span className="text-gray-500">{m.meeting_date}</span>
                </div>
                <Quote text={m.match_text} />
                <div className="mt-1">
                  <SourceLink m={m} />
                </div>
              </li>
            ))}
          </ul>
          {data && data.total > meetings.length && (
            <p className="mt-3 text-xs text-gray-500">
              Showing the {meetings.length} newest of {data.total} meetings.
            </p>
          )}
        </>
      )}
    </section>
  )
}
