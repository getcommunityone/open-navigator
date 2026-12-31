import { useMemo, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
  firstTopics,
  leftOutText,
  muchLeftOut,
  pctText,
  speakerName,
  speakerShares,
  speakersTitle,
  speakingTime,
  topicsTitle,
  type SpeakerShares,
} from '../../lib/meetingBreakdown'
import { sayWords } from '../../lib/topicWords'
import ChartFrame from '../chart/ChartFrame'
import PanelSkeleton from '../loading/PanelSkeleton'
import { goTo } from '../record/OnThisPage'
import type { SpeakerRole, SpeakerTurn } from '../SpeakerTurnTranscript'
import HowCalculated from '../stance/HowCalculated'
import { useTopicFilter, type TopicFilterState } from './TopicFilter'

/**
 * What the meeting was about and who spoke, near the top of its page (#5835). A topic is a button: it filters the page's
 * decisions and transcript, and says so. Each part shows only when the record has it.
 */

const TOPIC_BAR = '#0f766e'
const ROLE: Record<SpeakerRole, { label: string; one: string; color: string }> = {
  official: { label: 'Officials', one: 'Official', color: '#0f766e' },
  staff: { label: 'Staff', one: 'Staff', color: '#4d9991' },
  public: { label: 'Public speakers', one: 'Public speaker', color: '#6d28d9' },
  unknown: { label: 'Role not known', one: 'Speaker', color: '#78716c' },
}
const FIRST_SPEAKERS = 4
/** The speaker part's usual height (px) on a phone; `sm:` gives a computer's. It has from one row to four, a line and a button. */
const SPEAKERS_HEIGHT = 260

const TOPICS_METHOD =
  "Open Publica's AI sorted what was said at this meeting into topics and gave each its share of the conversation. We show its shares as it gives them. It doesn't say which minutes a topic covers, so pressing a topic shows the decisions and transcript lines that use the topic's own words. A computer made it, so it may contain errors."

const leftOutNote = (shares: SpeakerShares) => {
  const text = leftOutText(shares)
  return text
    ? `${text}: turns where someone may be a minor or a student, or spoke of their own health or personal case, and other turns by the same person. Across the meetings we have read, more of that time is residents speaking than officials, so the public's share here is more likely too low than too high. `
    : ''
}

const speakersMethod = (shares: SpeakerShares) =>
  `Each speaker's share of ${speakingTime(shares.seconds)} of speaking, timed in the transcript of the recording. A turn is timed to the start of the next one, so a short pause counts with the person before it. Long silences such as a recess, and the last turn, are not counted. ${leftOutNote(shares)}Officials are named in full only when our list of the government's officials confirms the name. Other names show as first name and last initial, and speakers we have no name for are counted together. A computer worked out who spoke and in what role, so it may contain errors.`

/** Small on the screen, 44 px to a finger. */
const TAP = "after:absolute after:-inset-x-2 after:-inset-y-4 after:content-['']"
const CLEAR =
  'inline-flex min-h-[44px] items-center rounded-full border border-[#0f766e] bg-white px-4 text-sm font-semibold text-[#0f766e] hover:bg-teal-50'

/** What the page is filtered to, what matched, and the way back to the whole meeting. */
function TopicNotice({ filter }: { filter: TopicFilterState }) {
  const { search } = useLocation()
  const { asked, picked, looked, words, decisions, lines, noun, at, loading, failed, press } = filter
  if (!asked) return null
  const link = (id: string, text: string) => (
    <Link to={{ search, hash: id }} replace onClick={() => goTo(id)} className={`relative whitespace-nowrap font-semibold text-teal-800 underline ${TAP}`}>
      {text}
    </Link>
  )
  const n = (count: number, one: string) => `${count.toLocaleString()} ${one}${count === 1 ? '' : 's'}`
  const parts = [
    ...(decisions ? [{ id: 'decisions', text: n(decisions, 'decision') }] : []),
    ...(lines ? [{ id: at, text: n(lines, `transcript ${noun}`) }] : []),
  ]
  const held = [...(decisions === null ? [] : ['decision']), ...(lines === null ? [] : [`transcript ${noun}`])]
  return (
    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg bg-teal-50 px-3 py-2 text-sm text-stone-900" data-testid="topic-notice">
      <p className="m-0 min-w-0 flex-1 basis-60">
        {!picked ? (
          <>“{asked}” isn’t a topic on record for this meeting, so the whole meeting is shown.</>
        ) : loading ? (
          <>Looking for {picked.label} in this meeting…</>
        ) : words ? (
          <>
            Showing <strong>{picked.label}</strong>:{' '}
            {parts.map((p, i) => (
              <span key={p.id}>
                {i > 0 && ' and '}
                {link(p.id, p.text)}
              </span>
            ))}{' '}
            that mention{parts.length === 1 && (decisions || lines) === 1 ? 's' : ''} {sayWords(looked)}.{failed && ' The transcript isn’t available right now.'}
          </>
        ) : failed ? (
          <>
            {held.length > 0 && <>No decision here mentions {sayWords(looked)}. </>}The transcript isn’t available right now, so the whole meeting is
            shown.
          </>
        ) : held.length > 0 ? (
          <>
            No {held.join(' or ')} here mentions {sayWords(looked)}, so we can’t show where <strong>{picked.label}</strong> came up. The whole meeting
            is shown.
          </>
        ) : (
          <>We have no decisions or transcript of this meeting to filter, so the whole page is shown.</>
        )}
      </p>
      <button
        type="button"
        className={CLEAR}
        onClick={() => {
          // The button goes away with the filter, so the keyboard goes back to the topic.
          document.querySelector<HTMLElement>('[data-topic][aria-pressed="true"]')?.focus()
          press(null)
        }}
      >
        {words ? 'Show the whole meeting' : 'Clear the topic'}
      </button>
    </div>
  )
}

function TopicTiles({ filter }: { filter: TopicFilterState }) {
  const [all, setAll] = useState(false)
  const { shares, picked } = filter
  // A topic from further down stays once its filter is cleared: the keyboard goes back to it.
  const [last, setLast] = useState(picked)
  if (picked && picked.key !== last?.key) setLast(picked)
  const first = firstTopics(shares, picked ?? last)
  const shown = all ? shares : first
  return (
    <>
      <div role="group" aria-label="Topics" data-testid="topic-tiles" className="grid grid-cols-2 gap-2 pb-2 sm:grid-cols-3 lg:grid-cols-4">
        {shown.map((s) => {
          const on = picked?.key === s.key
          return (
            <button
              key={s.key}
              type="button"
              data-topic={s.key}
              aria-pressed={on}
              onClick={() => filter.press(s)}
              className={`flex min-h-[44px] min-w-0 flex-col justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm focus-visible:outline focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-[#0f766e] ${
                on ? 'border-[#0f766e] bg-teal-50 text-stone-900 ring-2 ring-inset ring-[#0f766e]' : 'border-stone-300 bg-white text-stone-800 hover:bg-stone-50'
              }`}
            >
              {/* The name has the whole width, so a long word fits on a small phone. */}
              <span className="break-words leading-snug">{s.label}</span>
              {/* Every bar is as wide as the next, so they compare: the whole width is the whole meeting. */}
              <span className="flex w-full items-center gap-2">
                <span aria-hidden="true" className="block h-2 min-w-0 flex-1 rounded-sm bg-stone-200">
                  <span className="block h-2 rounded-sm" style={{ width: `${Math.min(100, s.pct)}%`, background: TOPIC_BAR }} />
                </span>
                <span className="w-9 shrink-0 text-right font-semibold tabular-nums">{pctText(s.pct)}</span>
              </span>
            </button>
          )
        })}
      </div>
      {shares.length > first.length && (
        <button type="button" aria-expanded={all} onClick={() => setAll((v) => !v)} className="mb-1 inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
          {all ? 'Show fewer' : `Show all ${shares.length} topics`}
        </button>
      )}
    </>
  )
}

function Speakers({ shares }: { shares: SpeakerShares }) {
  const [all, setAll] = useState(false)
  const partial = muchLeftOut(shares)
  const shown = all ? shares.rows : shares.rows.slice(0, FIRST_SPEAKERS)
  return (
    <ChartFrame
      titleAs="h2"
      title={speakersTitle(shares)}
      titleClassName="text-lg font-bold"
      caption={partial ? 'Share of the speaking time we can show' : 'Share of the speaking time'}
      controls={<HowCalculated caption={{ basis: null, method: speakersMethod(shares) }} />}
      headClassName="!flex-nowrap !items-start"
      legend={shares.roles.map(({ role }) => ({ key: role, label: ROLE[role].label, color: ROLE[role].color }))}
      rootProps={{ 'data-testid': 'speaker-shares' }}
    >
      {partial && (
        <p className="m-0 mt-1 text-sm text-stone-700" data-testid="left-out">
          {leftOutText(shares)}, so these are not shares of the whole meeting.
        </p>
      )}
      <ul className="m-0 my-2 list-none space-y-2 p-0">
        {shown.map((r) => (
          <li key={r.key} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-center gap-3 text-sm sm:grid-cols-[minmax(0,260px)_minmax(0,1fr)]">
            <span className="min-w-0 break-words text-stone-900">
              {speakerName(r)}
              {r.name && <span className="text-stone-600"> · {ROLE[r.role].one}</span>}
            </span>
            <span className="flex min-w-0 items-center gap-2">
              {/* The bar's full length, 100%, is the width left after the number. */}
              <span aria-hidden="true" className="h-3 rounded-sm" style={{ width: `calc((100% - 3rem) * ${(r.pct / 100).toFixed(4)})`, minWidth: 2, background: ROLE[r.role].color }} />
              <span className="shrink-0 font-semibold tabular-nums text-stone-900">{pctText(r.pct)}</span>
            </span>
          </li>
        ))}
      </ul>
      {shares.rows.length > FIRST_SPEAKERS && (
        <button type="button" aria-expanded={all} onClick={() => setAll((v) => !v)} className="mb-1 inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
          {all ? 'Show fewer' : `Show all ${shares.rows.length}`}
        </button>
      )}
    </ChartFrame>
  )
}

export default function MeetingBreakdown({
  topicsUrl,
  turns,
  turnsLoading = false,
}: {
  /** Open Publica's page for this meeting, whose topics these are. */
  topicsUrl?: string | null
  turns?: readonly SpeakerTurn[]
  /** The speaker turns are on their way: their usual height is held, so the page moves little when they come. */
  turnsLoading?: boolean
}) {
  const filter = useTopicFilter()
  // One row is always 100%: it says nothing about who spoke more.
  const speakers = useMemo(() => {
    const shares = speakerShares(turns)
    return shares && shares.rows.length > 1 ? shares : null
  }, [turns])
  const topics = filter && filter.shares.length > 0 ? filter : null
  if (!topics && !speakers && !turnsLoading && !filter?.asked) return null
  return (
    <section aria-label="Share of the meeting" className="mb-6 rounded-2xl border border-stone-200 bg-white px-4 py-4 max-sm:[&_.how-calculated-btn]:relative max-sm:[&_.how-calculated-btn]:after:absolute max-sm:[&_.how-calculated-btn]:after:-inset-[14px] max-sm:[&_.how-calculated-btn]:after:content-[''] sm:px-6" data-testid="meeting-breakdown">
      {topics && (
        <ChartFrame
          titleAs="h2"
          title={topicsTitle(topics.shares)}
          titleClassName="text-lg font-bold"
          caption="Press a topic to filter this page to it"
          controls={<HowCalculated caption={{ basis: null, method: TOPICS_METHOD }} />}
          headClassName="!flex-nowrap !items-start"
          legend={[{ key: 'share', label: 'Share of the conversation', color: TOPIC_BAR }]}
          source={
            topicsUrl && (
              <>
                Topics and shares by{' '}
                <a href={topicsUrl} target="_blank" rel="noopener noreferrer" className={`relative underline ${TAP}`}>
                  Open Publica
                </a>
              </>
            )
          }
          rootProps={{ 'data-testid': 'topic-shares' }}
        >
          <TopicTiles filter={topics} />
        </ChartFrame>
      )}
      <div role="status">{filter && <TopicNotice filter={filter} />}</div>
      {(speakers || turnsLoading) && (
        <div className={topics ? 'mt-4 border-t border-stone-200 pt-4' : ''}>
          {speakers ? <Speakers shares={speakers} /> : <PanelSkeleton what="who spoke" minHeight={SPEAKERS_HEIGHT} className="sm:!min-h-[210px]" />}
        </div>
      )}
    </section>
  )
}
