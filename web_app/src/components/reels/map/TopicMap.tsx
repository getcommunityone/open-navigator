// The Topic map of Reels (#5525): this meeting's clips by place, official, topic and time, and the same for all meetings. It
// opens over the card; a moment pressed here plays in Reels, and "Play all" makes a topic, a place, a state or the meeting
// the list it plays (#5589). From 1,024 px the timeline stays in view on the left.
import { useEffect, useId, useRef, useState } from 'react'
import { ChevronLeft } from 'lucide-react'
import { useMediaQuery } from '../../../hooks/useMediaQuery'
import { formatDateOnly } from '../../../lib/dates'
import { formatTimestamp } from '../../../lib/timestamp'
import { numbered } from '../../../utils/meetingTrack'
import { CLIP_DATE, REELS_WIDE, reelFromClip, type Reel, type ReelPlace } from '../../../utils/reels'
import { reelKey, type ReelChoice } from '../../../utils/reelChoice'
import { MAP_TAB_LABEL, MAP_TABS, moments, type MapTab, type When } from '../../../utils/reelMap'
import NeutralLineNote from '../../NeutralLineNote'
import LoadError from '../../loading/LoadError'
import PanelSkeleton from '../../loading/PanelSkeleton'
import { NO_DECISION_CLIPS } from '../MeetingPanel'
import MeetingTrack from '../MeetingTrack'
import PlayAll from '../PlayAll'
import TownPills from '../TownPills'
import { useMeetingMap } from '../useMeetingMap'
import { useSheet } from '../useSheet'
import AllFilter from './AllFilter'
import AllTowns from './AllTowns'
import { DARK_LOADING } from './mapColors'
import OfficialsTab from './OfficialsTab'
import PlacesTab from './PlacesTab'
import { TAB_ICON } from './tabIcons'
import TimelineTab from './TimelineTab'
import TopicsTab from './TopicsTab'

const scope = (on: boolean) => `min-h-[44px] flex-1 rounded-full px-3 text-[15px] font-bold disabled:opacity-40 ${on ? 'bg-[#0f766e] text-white' : 'text-stone-200 hover:bg-[#1d2b29]'}`

const NO_TOWNS: readonly ReelPlace[] = []

export default function TopicMap({ reel, tab, onTab, onClose, onPlay, onChoose, choice = null, startAll = false, own = NO_TOWNS }: {
  /** The clip the reader was on. */
  reel: Reel
  tab: MapTab
  onTab: (tab: MapTab) => void
  onClose: () => void
  onPlay: (reel: Reel) => void
  /** "Play all": this becomes the list Reels plays. */
  onChoose: (choice: ReelChoice) => void
  /** What Reels plays now. */
  choice?: ReelChoice | null
  /** Opens on All meetings, where another topic, place or state is chosen. */
  startAll?: boolean
  /** The reader's own towns (#5710). With one, All meetings is about these; with none, about every town. */
  own?: readonly ReelPlace[]
}) {
  const titleId = useId()
  const wide = useMediaQuery(REELS_WIDE)
  const { panel } = useSheet(onClose)
  // M closes the map as it opened it. The sheet keeps its keys from the page, so this listens beside it.
  const close = useRef(onClose)
  useEffect(() => {
    close.current = onClose
  })
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (reelKey(e) === 'map') close.current()
    }
    document.addEventListener('keydown', onKeyDown)
    return () => document.removeEventListener('keydown', onKeyDown)
  }, [])
  // The page under the map doesn't scroll, so its light scrollbar isn't beside the dark sheet (#5623).
  useEffect(() => {
    const page = document.documentElement.style
    const before = page.overflow
    page.overflow = 'hidden'
    return () => {
      page.overflow = before
    }
  }, [])
  // A clip with no meeting page has no map of one meeting: it opens on All meetings.
  const [all, setAll] = useState(startAll || reel.meetingId === null)
  // What All meetings is narrowed to. It opens on the topic Reels plays, and keeps the choice while the map is open.
  const [theme, setTheme] = useState(choice?.kind === 'theme' ? choice.value : null)
  const [when, setWhen] = useState<When>('any')
  // It opens on the town of the choice or of the clip the reader was on, when it is one of theirs; null is all of theirs.
  const start = own.find((p) => p.id === (choice?.kind === 'place' ? choice.value : (choice?.place ?? reel.jurisdictionId)))
  const [ownId, setOwnId] = useState(start?.id ?? (own.length === 1 ? own[0]!.id : null))
  // Every town, which a reader with their own asks for only when those have no clip.
  const [every, setEvery] = useState(own.length === 0)
  const scoped = every ? NO_TOWNS : ownId ? own.filter((p) => p.id === ownId) : own
  const [meetingId, setMeetingId] = useState(reel.meetingId)
  const [townId, setTownId] = useState(reel.jurisdictionId)
  const { data, isPending, isError, refetch } = useMeetingMap(meetingId)
  const body = useRef<HTMLDivElement>(null)
  // A new tab, meeting or scope starts at its top.
  useEffect(() => {
    body.current?.scrollTo?.({ top: 0 })
  }, [tab, all, meetingId, when, ownId])

  // Beside the timeline, the Timeline tab has nothing more to show: the map takes its place.
  const split = wide && !all
  const open = split && tab === 'timeline' ? 'map' : tab
  const tabs = MAP_TABS.filter((t) => !(split && t === 'timeline'))
  const head = data ? reelFromClip(data.moments[0]!) : null
  const town = head?.townName || 'this place'
  const jump = numbered(data?.moments ?? [])
  const row = { currentId: reel.id, onPlay }
  // The line of marks and its times, where the timeline isn't in view. A short phone has the line at the end of the tab, so
  // the tab keeps its room.
  const jumps = !split && !all && open !== 'timeline' && jump.length > 1
  const low = useMediaQuery('(max-height: 740px)')
  // The picture of officials needs the room too, on any phone (#5623).
  const short = low || open === 'officials'
  const track = jumps && <MeetingTrack moments={jump} currentId={reel.id} onPlay={onPlay} touch lead="Jump to a moment" current="The clip you were on" className={short ? 'mt-6' : undefined} />

  let shown: React.ReactNode
  if (all) {
    shown = (
      <AllTowns
        tab={open}
        onTown={(id, jurisdictionId) => {
          setMeetingId(id)
          setTownId(jurisdictionId)
          setAll(false)
          // The row pressed goes with its list: the keyboard stays in the map.
          panel.current?.focus()
        }}
        onChoose={onChoose}
        choice={choice}
        theme={theme}
        onTheme={setTheme}
        when={when}
        own={scoped}
        onOwn={setOwnId}
        onEvery={() => setEvery(true)}
        {...row}
      />
    )
  } else if (isPending) shown = <PanelSkeleton className={DARK_LOADING} what="this meeting" minHeight={320} />
  else if (isError) shown = <LoadError className="!text-stone-200" what="this meeting’s clips" onRetry={() => void refetch()} />
  else if (!data) {
    // The map is of decisions. A meeting with topic clips alone has none, so the place's clips are offered instead.
    shown = (
      <>
        <p className="text-[15px] text-stone-200">{NO_DECISION_CLIPS}</p>
        {townId && (
          <button type="button" onClick={() => onChoose({ kind: 'place', value: townId })} className="mt-3 min-h-[44px] rounded-full bg-[#0f766e] px-5 text-[15px] font-bold text-white hover:bg-[#115e59]">
            Play this place’s clips
          </button>
        )}
      </>
    )
  }
  else if (open === 'officials') shown = <OfficialsTab key={meetingId} data={data} town={town} {...row} />
  else if (open === 'topics') shown = <TopicsTab key={meetingId} data={data} {...row} />
  else if (open === 'timeline') shown = <TimelineTab data={data} {...row} />
  else shown = <PlacesTab key={meetingId} data={data} town={town} listed={split} {...row} />

  return (
    <div className="fixed inset-0 z-[70] flex justify-center bg-black/70 md:items-center md:p-6" onClick={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        data-testid="topic-map"
        onClick={(e) => e.stopPropagation()}
        className={`flex h-[100dvh] w-full flex-col bg-[#0f1716] text-white [color-scheme:dark] [scrollbar-color:#4b5f5b_transparent] focus:outline-none md:h-[min(860px,calc(100dvh-48px))] md:rounded-2xl md:shadow-2xl ${split ? 'max-w-[1000px] xl:max-w-[1240px]' : 'max-w-[640px]'}`}
      >
        <div className="shrink-0 border-b border-[#2c3a38] px-4 pb-3 pt-2">
          <div className="flex items-center gap-2">
            <button type="button" onClick={onClose} className="-ml-2 inline-flex min-h-[44px] items-center gap-1 rounded-full px-2 text-[15px] font-bold text-teal-200 hover:bg-[#1d2b29]">
              <ChevronLeft size={20} aria-hidden="true" />Back to Reels
            </button>
            <h2 id={titleId} className="ml-auto text-lg font-bold">Topic map</h2>
          </div>
          <div role="group" aria-label="Which clips" className="mt-1 flex gap-1 rounded-full bg-[#16211f] p-1 md:max-w-sm">
            <button type="button" aria-pressed={!all} onClick={() => setAll(false)} disabled={meetingId === null} className={scope(!all)}>One meeting</button>
            <button type="button" aria-pressed={all} onClick={() => setAll(true)} className={scope(all)}>All meetings</button>
          </div>
          {/* One town has nothing to switch to: its name heads the list. */}
          {all && (own.length > 1 || (own.length > 0 && every)) && (
            <TownPills
              places={own}
              picked={every ? undefined : ownId}
              onPick={(id) => {
                setOwnId(id)
                setEvery(false)
              }}
              className="mt-2"
            />
          )}
          {all && <AllFilter theme={theme} onTheme={setTheme} when={when} onWhen={setWhen} places={scoped.map((p) => p.id)} />}
          {!all && data && meetingId !== null && (
            <div className="mt-2 flex items-center gap-2">
              <select
                aria-label="Meeting"
                value={meetingId}
                onChange={(e) => setMeetingId(Number(e.target.value))}
                data-testid="map-meeting"
                className="min-h-[44px] w-full min-w-0 rounded-lg border border-[#44524f] bg-[#16211f] px-3 text-[15px] font-semibold text-white"
              >
                {!data.town_meetings.some((m) => m.event_meeting_id === meetingId) && (
                  <option value={meetingId}>{[head?.place, formatDateOnly(data.meeting.meeting_date, CLIP_DATE)].filter(Boolean).join(' · ')}</option>
                )}
                {data.town_meetings.map((m) => (
                  <option key={m.event_meeting_id} value={m.event_meeting_id}>
                    {[head?.place, formatDateOnly(m.meeting_date, CLIP_DATE) ?? 'No date', m.body_name, moments(m.moments)].filter(Boolean).join(' · ')}
                  </option>
                ))}
              </select>
              <PlayAll count={data.moments.length} of="this meeting, in order" onPress={() => onChoose({ kind: 'meeting', value: String(meetingId) })} />
            </div>
          )}
          <nav aria-label="Topic map" className="mt-2 grid auto-cols-fr grid-flow-col gap-1">
            {tabs.map((t) => {
              const Icon = TAB_ICON[t]
              const on = t === open
              return (
                <button key={t} type="button" onClick={() => onTab(t)} aria-current={on ? 'true' : undefined} className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-lg text-[13px] font-bold ${on ? 'bg-[#134e4a] text-white' : 'text-stone-300 hover:bg-[#1d2b29]'}`}>
                  <Icon size={18} aria-hidden="true" />{MAP_TAB_LABEL[t]}
                </button>
              )
            })}
          </nav>
        </div>
        <div className="flex min-h-0 flex-1">
          {split && data && (
            <section aria-label="Meeting timeline" className="w-[400px] shrink-0 overflow-y-auto overscroll-contain border-r border-[#2c3a38] p-4" tabIndex={0}>
              <TimelineTab data={data} {...row} />
            </section>
          )}
          <div ref={body} className="min-w-0 flex-1 overflow-y-auto overscroll-contain p-4" data-testid="map-body" tabIndex={0} role="region" aria-label={MAP_TAB_LABEL[open]}>
            {shown}
            {short && track}
            <NeutralLineNote className="mt-6 text-xs leading-snug text-stone-400" />
          </div>
        </div>
        {jumps && open !== 'officials' && (
          <div className="shrink-0 border-t border-[#2c3a38] px-4 [@media(max-height:620px)]:hidden pb-[max(8px,env(safe-area-inset-bottom))] pt-2">
            {!short && track}
            <ul aria-label="Jump to a moment" className="m-0 mt-1.5 flex list-none gap-2 overflow-x-auto p-0 pb-1 [scrollbar-width:thin]">
              {jump.map(({ n, reel: r }) => {
                const on = r.id === reel.id
                return (
                  <li key={r.id} className="shrink-0">
                    <button type="button" onClick={() => onPlay(r)} aria-current={on ? 'true' : undefined} aria-label={`${formatTimestamp(r.start)}: ${r.headline}`} className={`min-h-[44px] rounded-full px-4 text-[15px] font-bold tabular-nums ${on ? 'bg-[#fcd34d] text-stone-900' : 'bg-[#1d2b29] text-teal-200 hover:bg-[#29403c]'}`}>
                      <span className={`mr-2 ${on ? '' : 'text-stone-300'}`}>{n}</span>
                      {formatTimestamp(r.start)}
                    </button>
                  </li>
                )
              })}
            </ul>
          </div>
        )}
      </div>
    </div>
  )
}
