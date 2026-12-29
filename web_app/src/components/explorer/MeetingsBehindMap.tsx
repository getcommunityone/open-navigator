import { useId, useMemo, type ReactNode } from 'react'
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchCountedMeetings, fetchTopicDecisions, fetchTopicMeetings, fetchTopicPlaceMeetings, type CountedMeeting, type TopicDecision } from '../../api/topics'
import { formatDateOnly } from '../../lib/dates'
import { excerptAroundMark, highlightSnippet } from '../../lib/highlight'
import { meetingPageHref } from '../../lib/meetingHref'
import { readableCase } from '../../lib/readableCase'
import { isDecidedOutcome } from '../../utils/decisionViews'
import type { MeetingTopic } from '../../utils/meetingTopics'
import { outcomeBadge, plainHeadline, plainMeetingTitle, voteText } from '../feed/posts'
import LoadError from '../loading/LoadError'
import InlineSkeleton from '../loading/InlineSkeleton'
import { busyProps } from '../loading/words'

export const PAGE = 10
export const DECIDED_SHOWN = 3
const stale = 10 * 60_000
const LONG_DATE = { year: 'numeric', month: 'long', day: 'numeric' } as const

/** The open county's governments: the ids its figure on the map is added up from, and the names only one of them has. */
export interface CountyGovernments {
  ids: readonly string[]
  names: ReadonlySet<string>
}

interface Props {
  topic: MeetingTopic
  topicId: number | null | undefined
  /** The open state's two-letter code; null for the whole country. */
  state: string | null
  /** The area as the map's title names it: "the United States", "Alabama", "Chilton County, Alabama". */
  place: string
  /** Set when a county is open. */
  county?: CountyGovernments | null
  /** The panel's "mentioned it" figure for the same area. The heading prints a number only when it is this one. */
  panelCount: number | null | undefined
  /** False while the map is still working out which governments the open county has. */
  ready?: boolean
  /** True when it can't be worked out: the county's shapes or places did not load. */
  failed?: boolean
}

/** The topic's own decisions here that settled something, newest first. An update, a discussion or a delay is not one. */
export function decidedHere(decisions: readonly TopicDecision[], county: CountyGovernments | null): TopicDecision[] {
  return decisions
    .filter((d) => d.relevance === 'on_topic' && isDecidedOutcome(d.outcome) && outcomeBadge(d.outcome))
    .filter((d) => !county || county.names.has((d.jurisdiction_name ?? '').toLowerCase()))
    .sort((a, b) => (b.meeting_date ?? '').localeCompare(a.meeting_date ?? ''))
    .slice(0, DECIDED_SHOWN)
}

/** The words around the match, with one mark where the text is cut, not two. */
const passage = (text: string) => excerptAroundMark(text, 160).replace(/(?:\s*(?:…|\.{3}))+$/, ' …')

const townOf = (r: { jurisdiction_name?: string | null; state_code?: string | null }) => [r.jurisdiction_name, r.state_code].filter(Boolean).join(', ')

/** One record: its title opens our own page. A recording we have no page for keeps its title as plain words. */
function Row({ href, title, where, date, chip, children }: { href?: string; title: string; where: string; date?: string | null; chip?: ReactNode; children?: ReactNode }) {
  const words = (
    <>
      <span className={`block text-[15px] font-semibold leading-snug text-slate-900 ${href ? 'underline decoration-slate-400 underline-offset-2 group-hover:decoration-slate-900' : ''}`}>{title}</span>
      <span className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1 text-[13px] text-slate-600">
        {chip}
        <span>{[where, formatDateOnly(date, LONG_DATE)].filter(Boolean).join(' · ')}</span>
      </span>
    </>
  )
  return (
    <li className="py-2">
      {href ? (
        <Link to={href} className="group block min-h-11">
          {words}
        </Link>
      ) : (
        <div className="min-h-11">{words}</div>
      )}
      {children}
    </li>
  )
}

const ROWS = 'm-0 mt-1 list-none divide-y divide-slate-200 border-y border-slate-200 p-0'
const HEAD = '!font-sans text-[17px] font-semibold leading-snug text-slate-900'

/**
 * What is behind the map's colours (#5597): the meetings its "mentioned it" figure counts, newest first, each opening our
 * own page. What was decided on the topic itself comes first and apart, so a passing mention never reads as a decision.
 */
export default function MeetingsBehindMap({ topic, topicId, state, place, county = null, panelCount, ready = true, failed = false }: Props) {
  const headingId = useId()
  const ids = county?.ids ?? null
  const scope = ids ? ids.join(',') : ''
  const has = !ids || ids.length > 0
  const list = useInfiniteQuery({
    queryKey: ['counted-meetings', topic.slug, state ?? '', scope],
    queryFn: ({ pageParam }) => fetchCountedMeetings(topic.slug, { state, jurisdictionIds: ids }, { limit: PAGE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last, pages) => {
      const got = pages.reduce((n, p) => n + (p.items?.length ?? 0), 0)
      return last.items?.length && got < (last.total ?? 0) ? got : undefined
    },
    enabled: ready && has,
    staleTime: stale,
    retry: 1,
  })
  const decisions = useQuery({
    queryKey: ['map-decisions', topicId, state],
    queryFn: () => fetchTopicDecisions(topicId!, { state: state!, limit: 60 }),
    enabled: topicId != null && Boolean(state),
    staleTime: stale,
    retry: 1,
  })
  // The words themselves, where the topic's own lists hold the passage. The count never comes from them.
  const passages = useQuery({
    queryKey: ['map-passages', topicId, state, scope],
    queryFn: async () => {
      const out: Record<string, { text: string; start: number | null }> = {}
      if (ids) for (const m of (await fetchTopicPlaceMeetings(topicId!, state!, [...ids], 50)).items) if (m.snippet) out[m.meeting_id] = { text: m.snippet, start: m.start_seconds ?? null }
      if (!ids) for (const m of (await fetchTopicMeetings(topicId!, { state: state!, limit: 60 })).items) if (m.excerpt && m.excerpt_source !== 'openpublica_summary') out[m.video_id] = { text: m.excerpt, start: m.start_seconds ?? null }
      return out
    },
    enabled: ready && has && topicId != null && Boolean(state),
    staleTime: stale,
    retry: 1,
  })

  const decided = useMemo(() => (ready && state ? decidedHere(decisions.data?.on_topic ?? [], county) : []), [ready, state, decisions.data, county])
  const mentioned = topic.mentioned ?? topic.subject
  const first = list.data?.pages[0]
  const total = first?.total ?? null
  const rows: CountedMeeting[] = list.data?.pages.flatMap((p) => p.items ?? []) ?? []
  // One number for one thing: the heading repeats the panel's figure, or says none.
  const count = has && total != null && total > 0 && total === panelCount ? total : null
  const none = `We hold no recorded meeting in ${place} that mentioned ${mentioned}.`

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-4" data-testid="meetings-behind-map">
      {decided.length ? (
        <section aria-labelledby={`${headingId}-decided`} data-testid="map-decided">
          <h2 id={`${headingId}-decided`} className={HEAD}>
            Decided in {place}
          </h2>
          <ul className={ROWS}>
            {decided.map((d) => (
              <Row
                key={d.event_decision_id}
                href={`/decisions/${encodeURIComponent(d.event_decision_id)}`}
                title={plainHeadline(d.title)}
                where={townOf(d)}
                date={d.meeting_date}
                chip={
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[13px] font-semibold text-slate-800">
                    {[outcomeBadge(d.outcome), voteText(d.vote_yes, d.vote_no)].filter(Boolean).join(', ')}
                  </span>
                }
              />
            ))}
          </ul>
        </section>
      ) : null}
      <section aria-labelledby={headingId} data-testid="map-meetings">
        <h2 id={headingId} className={HEAD}>
          Meetings that mentioned {mentioned} in {place}
          {count != null ? `: ${count.toLocaleString('en-US')}` : null}
        </h2>
        {failed ? (
          <LoadError what="the meetings" />
        ) : !ready || (has && list.isPending) ? (
          <p className="mt-1 text-sm">
            <InlineSkeleton width="30ch" />
          </p>
        ) : !has ? (
          <p className="mt-1 text-[15px] text-slate-700">{none}</p>
        ) : list.isError && !rows.length ? (
          <LoadError what="the meetings" onRetry={() => void list.refetch()} />
        ) : !first?.available ? (
          <p className="mt-1 text-[15px] text-slate-700">The list of meetings isn’t available right now.</p>
        ) : !rows.length ? (
          <p className="mt-1 text-[15px] text-slate-700">{none}</p>
        ) : (
          <>
            <p className="m-0 mt-0.5 text-[13px] leading-snug text-slate-600">Newest first. The words came up at least once. That doesn’t mean anything was decided.</p>
            <ul className={ROWS}>
              {rows.map((m) => {
                const said = passages.data?.[m.video_id]
                const title = readableCase(plainMeetingTitle(m.title))
                return (
                  <Row
                    key={m.video_id}
                    href={meetingPageHref({ videoId: m.video_id, startSeconds: said?.start })}
                    title={title || (m.jurisdiction_name ? `Meeting in ${m.jurisdiction_name}` : 'Meeting')}
                    where={townOf(m)}
                    date={m.date}
                  >
                    {said ? <p className="m-0 mt-0.5 text-[14px] leading-snug text-slate-800">“{highlightSnippet(passage(said.text))}”</p> : null}
                  </Row>
                )
              })}
            </ul>
            {list.isFetchNextPageError ? <LoadError what="more meetings" onRetry={() => void list.fetchNextPage()} /> : null}
            {list.hasNextPage && !list.isFetchNextPageError ? (
              <button type="button" onClick={() => void list.fetchNextPage()} {...busyProps(list.isFetchingNextPage, 'mt-1 min-h-11 text-[15px] font-semibold text-teal-800 hover:underline')}>
                Show more
              </button>
            ) : null}
          </>
        )}
      </section>
    </div>
  )
}
