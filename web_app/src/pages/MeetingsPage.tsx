// /meetings (#5596): what is coming up, and what past meetings decided, for one state or all of them. The state and the filters
// are in the address, so every heading, count and link says what the lists hold.
import { useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import HomeTalking from '../components/home/HomeTalking'
import ComingUp from '../components/meetings/ComingUp'
import { FOCUS, LINK } from '../components/meetings/look'
import { meetingDay } from '../components/meetings/PastMeetingCard'
import PastMeetings, { usePastMeetings } from '../components/meetings/PastMeetings'
import { meetingPost } from '../components/feed/posts'
import MeetingThumbnail from '../components/MeetingThumbnail'
import NeutralLineNote from '../components/NeutralLineNote'
import PageBreadcrumb from '../components/PageBreadcrumb'
import { STATE_CHOICES } from '../components/say/sayWords'
import { useSavedState } from '../contexts/LocationContext'
import { meetingsView, stateCode, withFilter, withoutFilters, withState, type MeetingsView } from '../utils/meetingsPage'

const NO_FILTERS = { topic: null, body: null, when: null, split: false }

/** The page's name over a picture from the newest meeting listed, which the credit names and opens. */
function Banner({ view, children }: { view: MeetingsView; children: React.ReactNode }) {
  const newest = usePastMeetings({ state: view.state, ...NO_FILTERS }).items[0]
  const post = newest?.video_id ? meetingPost(newest) : null
  return (
    <header className="relative flex min-h-[170px] flex-col justify-end overflow-clip rounded-2xl bg-[#134e4a] text-white min-[900px]:min-h-[210px]" data-testid="meetings-banner">
      {post && <MeetingThumbnail fill videoId={newest!.video_id} alt="" />}
      <div className="z-[1] flex flex-1 flex-col justify-end bg-[linear-gradient(to_top,rgba(0,0,0,0.85),rgba(0,0,0,0.6))] px-4 pb-4 min-[900px]:px-6 min-[900px]:pb-5">
        <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
          <div className="min-w-0">
            <h1 className="m-0 font-display text-3xl font-bold leading-tight text-white min-[900px]:text-4xl">Meetings in {view.place}</h1>
            <p className="m-0 mt-0.5 text-[15px] text-stone-100">What is coming up, and what past meetings decided.</p>
          </div>
          {children}
        </div>
        {/* After the state picker, the page's first control, and drawn above the title. */}
        {post?.meetingUrl && (
          <p className="order-first m-0 mb-auto text-right text-xs">
            <Link to={post.meetingUrl} className="inline-flex min-h-[44px] items-center text-stone-100 underline underline-offset-2 focus-visible:outline focus-visible:outline-2 focus-visible:outline-white">
              {/* Its own dark ground: the picture can be a page of small print. */}
              <span className="rounded bg-black/70 px-2 py-0.5">Picture: {[post.place, meetingDay(newest!.date)].filter(Boolean).join(', ')}</span>
            </Link>
          </p>
        )}
      </div>
    </header>
  )
}

export default function MeetingsPage() {
  const [sp, setSp] = useSearchParams()
  const saved = useSavedState()
  const view = meetingsView(sp, saved)
  // The state the reader's saved town starts the page on goes into the address, so a shared link shows the same lists.
  const start = stateCode(sp.get('state')) ? null : view.state
  useEffect(() => {
    if (start) setSp((now) => withState(now, start), { replace: true })
  }, [start, setSp])

  const allStates = view.state && <Link to={{ search: `?${withState(sp, null)}` }} className={LINK}>See all states</Link>
  return (
    <div data-testid="meetings-page" className="mx-auto w-full max-w-[1240px] px-4 pb-12 pt-1 min-[900px]:px-6 min-[900px]:pt-6">
      <PageBreadcrumb className="mb-0 text-sm text-stone-600 max-[899px]:[&_a]:inline-flex max-[899px]:[&_a]:min-h-[44px] max-[899px]:[&_a]:items-center min-[900px]:mb-3" items={[{ label: 'Home', to: '/' }, { label: 'Meetings' }]} />
      <Banner view={view}>
        <label className="flex min-w-0 max-w-full items-center gap-2 text-[15px] font-semibold text-white">
          State
          <select
            data-testid="meetings-state"
            value={view.state ?? ''}
            onChange={(e) => setSp(withState(sp, e.target.value || null))}
            className={`h-11 min-w-0 rounded-lg border border-stone-400 bg-white px-3 text-base font-normal text-stone-900 ${FOCUS} focus-visible:outline-white`}
          >
            <option value="">All states</option>
            {STATE_CHOICES.map((o) => <option key={o.code} value={o.code}>{o.name}</option>)}
          </select>
        </label>
      </Banner>
      {view.city && <p className="m-0 mt-2 text-sm text-stone-700" data-testid="meetings-town-note">These lists are by state, so they show all of {view.place}, not {view.city} alone.</p>}
      <div className="mt-4 space-y-4">
        <ComingUp key={`coming-${view.state ?? ''}`} view={view} allStates={allStates} />
        <HomeTalking state={view.state} />
      </div>
      <div className="mt-6">
        <PastMeetings view={view} onFilter={(key, value) => setSp(withFilter(sp, key, value), { replace: true })} onClear={() => setSp(withoutFilters(sp), { replace: true })} allStates={allStates} />
      </div>
      <p className="m-0 mt-6 text-base">
        <Link to={`/search?${new URLSearchParams({ types: 'meetings', ...(view.state ? { state: view.state } : {}) })}`} className={LINK}>Search every recorded meeting</Link>
      </p>
      <NeutralLineNote className="mt-4 text-sm text-stone-700" />
    </div>
  )
}
