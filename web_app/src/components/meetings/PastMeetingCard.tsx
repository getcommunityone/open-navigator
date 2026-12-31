// One past meeting on /meetings (#5596): its recording's picture, the lead decision's headline, where and when, the result with
// its vote, and how many decisions there are. The words come from the feed's own card (feed/posts.ts), so one meeting reads the
// same in both.
import { Link } from 'react-router-dom'
import { Landmark } from 'lucide-react'
import type { MeetingCard } from '../../api/meetings'
import { formatDateOnly } from '../../lib/dates'
import { themeLabel, voteOnRecord } from '../../utils/meetingsPage'
import { outcomeTone } from '../../utils/decisionOutcome'
import { fmt } from '../../utils/stanceGame'
import { meetingPost, outcomeInFull } from '../feed/posts'
import MeetingThumbnail from '../MeetingThumbnail'
import { TONE_CLASS } from '../record/recordText'

const ring = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white'

// eslint-disable-next-line react-refresh/only-export-components
export const meetingDay = (date: string | null): string | null => formatDateOnly(date, { month: 'short', day: 'numeric', year: 'numeric' })

export default function PastMeetingCard({ meeting: m }: { meeting: MeetingCard }) {
  const p = meetingPost(m)
  const lead = m.lead_decision
  const topic = themeLabel(lead?.theme)
  const day = meetingDay(m.date)
  return (
    // The words sit on their own dark ground, so they can be read over any picture. It is raised with a z-index and is not
    // `relative`: the headline's link is measured from the whole card, so a press anywhere on it opens the meeting.
    <article className="relative flex min-h-[250px] flex-col justify-end overflow-clip rounded-2xl bg-[#134e4a] text-white" data-testid="past-card">
      {m.video_id && <MeetingThumbnail fill videoId={m.video_id} alt="" />}
      <div className="z-[1] bg-[linear-gradient(to_top,rgba(0,0,0,0.9),rgba(0,0,0,0.72)_calc(100%-56px),transparent)] px-4 pb-3.5 pt-[60px]">
        <p className="m-0 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-[13px] font-bold">
          <span className="inline-flex items-center gap-1 rounded-md bg-[#0f766e] px-2 py-0.5 text-white"><Landmark size={13} aria-hidden="true" />Public meeting</span>
          {topic && <span className="text-stone-100" data-testid="past-topic">{topic}</span>}
        </p>
        <h3 className="m-0 mt-1.5 break-words font-display text-lg font-bold leading-snug text-white">
          {p.meetingUrl ? <Link to={p.meetingUrl} className={`text-white no-underline after:absolute after:inset-0 after:content-[''] hover:underline ${ring}`}>{p.headline}</Link> : p.headline}
        </h3>
        <p className="m-0 mt-0.5 text-sm font-semibold text-stone-100">
          {/* The room a finger needs is all below the town's name: above it is the headline, which opens the meeting. */}
          {p.placeUrl ? <Link to={p.placeUrl} className={`relative -mb-6 inline-flex min-h-[44px] items-start text-white underline underline-offset-2 ${ring}`}>{p.place}</Link> : p.place}
          {p.body && ` · ${p.body}`}
          {day && <> · <span className="whitespace-nowrap">{day}</span></>}
        </p>
        <p className="m-0 mt-2 flex flex-wrap items-center gap-x-2.5 gap-y-1 text-sm">
          {/* The site's own result colours (#5861), as on Home, in Reels and on the decision's page: the word is always there. */}
          {p.outcome ? <span className={`rounded-full px-3 py-0.5 font-bold ${TONE_CLASS[outcomeTone(p.outcome)]}`} data-testid="past-result">{p.outcome}</span> : <span className="line-clamp-2 font-semibold" data-testid="past-result">{outcomeInFull(lead?.outcome) ?? 'No result on record'}</span>}
          <span data-testid="past-vote">{voteOnRecord(lead?.yes, lead?.no)}</span>
        </p>
        <p className="m-0 mt-1 text-sm text-stone-100" data-testid="past-decisions">{fmt(m.decision_count)} {m.decision_count === 1 ? 'decision' : 'decisions'} at this meeting</p>
      </div>
    </article>
  )
}
