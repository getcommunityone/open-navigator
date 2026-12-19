import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { fetchTopicMeetings, fetchTopicSummaryMeetings, type TopicMeeting, type TopicMeetingList as TopicMeetingListData } from '../api/topics'
import { StoryCard, TRANSCRIPT_LENS, type Lens, type RenderCard } from './StoryLenses'
import HeadlineSummary, { pickHeadline } from './HeadlineSummary'
import { highlightSnippet } from '../lib/highlight'
import { inferThumbnailKind } from '../lib/youtubeThumbnail'
import { meetingPageHref } from '../lib/meetingHref'
import { useNavigate } from 'react-router-dom'
import { busyProps } from './loading/words'

const VIRAL_TOPIC_ID = 100902

const VIRAL_LENS: Lens = {
  id: 'viral',
  em: '📈',
  label: 'Viral',
  desc: 'Unusual view spikes compared to channel baseline',
  clr: '#c0432a',
}

/**
 * TopicMeetingList — meetings whose transcript matched a curated topic's
 * keywords (GET /api/topics/{id}/meetings, dbt topic_transcript_link; #500).
 *
 * Every tile quotes WHERE the topic comes up: a verbatim transcript passage with
 * the matched words highlighted (CLAUDE.md "Show the Match Evidence"). The
 * passage is stored in dbt, so it also works where production transcripts carry
 * no content (#496). Real data only: honest loading / error / empty states.
 */

const PAGE_SIZE = 12

interface TopicMeetingListProps {
  topicId: number
  topicName: string
  /** 2-letter state code — the same scope the page label shows. */
  state?: string
  /** City / jurisdiction — the same scope the page label shows. */
  city?: string
  /** Scope shown in the heading ("Georgia", "Atlanta"); omitted = national. */
  placeLabel?: string
}

export function toCard(m: TopicMeeting): RenderCard {
  let when = ''
  if (m.date) {
    const d = new Date(`${m.date}T00:00:00`)
    if (!Number.isNaN(d.getTime())) {
      when = d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
    }
  }
  const place = m.city || m.jurisdiction_name || ''
  const isViral = m.viral_level != null
  const stats: RenderCard['stats'] = []
  if (isViral) {
    stats.push({
      v: m.viral_stars || `${m.viral_level}★`,
      l: m.view_z_score != null ? `${m.view_z_score}σ` : 'spike',
      tone: (m.viral_level ?? 0) >= 4 ? 'red' : 'amber',
    })
    if (m.view_count != null) {
      stats.push({
        v: m.view_count.toLocaleString(),
        l: m.channel_mean_views != null ? `vs ${Math.round(m.channel_mean_views).toLocaleString()} avg` : 'views',
        tone: 'plain',
      })
    }
    if (m.peak_timestamp_label) {
      stats.push({
        v: m.peak_timestamp_label,
        l: m.peak_timestamp_mentions != null ? `${m.peak_timestamp_mentions} mentions` : 'peak moment',
        tone: 'purple',
      })
    }
  }
  // A topic meeting carries no analysis summary, only a recording title, so an AI
  // headline (when present) supplies the line and summary. The matched passage
  // (excerpt) stays: the headline is extra context, never a replacement (#1846).
  const hl = pickHeadline(false, m)
  return {
    h: hl?.title || m.title || 'Meeting recording',
    headline: hl ? <HeadlineSummary hasAnalysis={false} headline={m} /> : undefined,
    stats,
    juris: place,
    when,
    // #3069: our meeting page (video on top, summary below), never the recording's own site.
    url: meetingPageHref({ url: m.meeting_url, videoId: m.video_id, youtubeId: m.youtube_id, startSeconds: m.start_seconds }),
    stateCode: m.state_code || undefined,
    videoId: m.youtube_id || m.video_id || undefined,
    date: m.date || undefined,
    // Icon for the "no video preview" cover, from the meeting's own title and
    // matched passage (the <mark> tags are stripped first).
    kind: inferThumbnailKind(`${m.title ?? ''} ${(m.excerpt ?? '').replace(/<\/?mark>/g, '')}`),
    excerpt: m.excerpt ? (isViral ? m.excerpt : highlightSnippet(m.excerpt)) : undefined,
  }
}

const SUMMARY_PAGE_SIZE = 6

/**
 * #3265: Open Publica meetings whose AI summary names the topic though their transcript matched none of its phrases.
 * Listed apart, under the transcript meetings, and never added to the count above: a second chance to match would
 * rank Open Publica's coverage, not the place. Each tile quotes the summary, labelled as such. Shows nothing when
 * there are none (or the serving copy lacks the table).
 */
export function SummaryMeetingsView({
  topicName,
  total,
  items,
  onOpen,
}: {
  topicName: string
  total: number
  items: TopicMeeting[]
  onOpen: (m: TopicMeeting) => void
}) {
  if (items.length === 0) return null
  return (
    <div className="mt-6 border-t border-gray-100 pt-4" data-testid="topic-summary-meetings">
      <h3 className="text-sm font-semibold text-gray-900">
        Also in Open Publica&apos;s meeting summaries
        <span className="font-normal text-gray-500"> · {total.toLocaleString()} {total === 1 ? 'meeting' : 'meetings'}</span>
      </h3>
      <p className="mb-3 text-xs text-gray-500">
        These summaries mention {topicName}, but our transcript search didn&apos;t find its phrases. The quote is from
        the summary, not the recording. They aren&apos;t in the count above.
      </p>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((m) => (
          <StoryCard
            key={m.video_id}
            card={toCard(m)}
            lens={TRANSCRIPT_LENS}
            saved={false}
            onToggleSave={() => {}}
            onOpen={() => onOpen(m)}
          />
        ))}
      </div>
    </div>
  )
}

function SummaryMeetings({ topicId, topicName, state, city }: { topicId: number; topicName: string; state?: string; city?: string }) {
  const navigate = useNavigate()
  const { data } = useQuery<TopicMeetingListData>({
    queryKey: ['topic-summary-meetings', topicId, state ?? null, city ?? null],
    queryFn: () => fetchTopicSummaryMeetings(topicId, { state, city, limit: SUMMARY_PAGE_SIZE }),
  })
  const items = data?.items ?? []
  return (
    <SummaryMeetingsView
      topicName={topicName}
      total={data?.total ?? items.length}
      items={items}
      onOpen={(m) => {
        // No start time: a summary passage has no moment in the recording.
        const target = meetingPageHref({ url: m.meeting_url, videoId: m.video_id, youtubeId: m.youtube_id })
        if (target) navigate(target)
      }}
    />
  )
}

export default function TopicMeetingList({ topicId, topicName, state, city, placeLabel }: TopicMeetingListProps) {
  const navigate = useNavigate()
  const { data, isLoading, isError, isFetchingNextPage, hasNextPage, fetchNextPage } =
    useInfiniteQuery<TopicMeetingListData>({
      queryKey: ['topic-meetings', topicId, state ?? null, city ?? null],
      queryFn: ({ pageParam }) =>
        fetchTopicMeetings(topicId, { state, city, limit: PAGE_SIZE, offset: pageParam as number }),
      initialPageParam: 0,
      getNextPageParam: (last, all) => {
        const loaded = all.reduce((n, p) => n + p.items.length, 0)
        return last.items.length > 0 && loaded < last.total ? loaded : undefined
      },
    })

  const items = data?.pages.flatMap((p) => p.items) ?? []
  const total = data?.pages[0]?.total ?? 0
  const scope = placeLabel || 'National'
  const isViralTopic = topicId === VIRAL_TOPIC_ID

  return (
    <section className="mb-6 rounded-lg bg-white p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold text-gray-900">
          {isViralTopic ? 'Viral meetings' : `Meetings that discuss ${topicName}`}
          <span className="font-normal text-gray-500"> · {scope}</span>
        </h2>
        {!isLoading && !isError && (
          <span className="text-sm text-gray-500 tabular-nums">
            {total.toLocaleString()} {total === 1 ? 'meeting' : 'meetings'}
          </span>
        )}
      </div>
      <p className="mb-4 text-xs text-gray-500">
        {isViralTopic
          ? 'Meeting videos with unusual YouTube view spikes compared to their channel baseline, ranked by standard deviations (σ) and paired with clustered comment timestamps when available.'
          : "Transcripts that mention the topic's keywords. Each tile quotes the passage, with the matched words highlighted."}
      </p>

      {isLoading ? (
        <p className="py-6 text-center text-sm text-gray-500">Loading meetings…</p>
      ) : isError ? (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          Couldn&apos;t load meetings for this topic. Please try again.
        </div>
      ) : items.length === 0 ? (
        <p className="py-6 text-center text-sm text-gray-500">
          No meeting transcripts mention {topicName} in {scope} yet.
        </p>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {items.map((m) => (
              <StoryCard
                key={m.video_id}
                card={toCard(m)}
                lens={m.viral_level != null ? VIRAL_LENS : TRANSCRIPT_LENS}
                saved={false}
                onToggleSave={() => {}}
                onOpen={() => {
                  const target = meetingPageHref({ url: m.meeting_url, videoId: m.video_id, youtubeId: m.youtube_id, startSeconds: m.start_seconds })
                  if (target) navigate(target)
                }}
              />
            ))}
          </div>
          {hasNextPage && (
            <div className="mt-4 flex justify-center">
              <button
                type="button"
                onClick={() => fetchNextPage()}
                {...busyProps(
                  isFetchingNextPage,
                  'rounded-full border border-gray-300 bg-white px-4 py-2 text-sm font-medium text-gray-700 transition-colors hover:border-primary-500 hover:text-primary-700 disabled:opacity-50',
                )}
              >
                Show more ({(total - items.length).toLocaleString()} left)
              </button>
            </div>
          )}
        </>
      )}
      {!isViralTopic && !isLoading && !isError && (
        <SummaryMeetings topicId={topicId} topicName={topicName} state={state} city={city} />
      )}
    </section>
  )
}
