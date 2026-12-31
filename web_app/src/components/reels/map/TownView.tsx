// One of the reader's towns in the Topic map (#5710), over all its meetings: the places its clips name and its meetings to
// choose from, or who spoke on its decisions.
import { useState } from 'react'
import { ChevronRight } from 'lucide-react'
import type { Moment } from '../../../api/reelMap'
import { formatDateOnly } from '../../../lib/dates'
import { decisions } from '../../../utils/officialWeb'
import { byMeeting } from '../../../utils/reelMap'
import { CLIP_DATE } from '../../../utils/reels'
import LoadError from '../../loading/LoadError'
import PanelSkeleton from '../../loading/PanelSkeleton'
import { useTownMap } from '../useMeetingMap'
import { DARK_LOADING } from './mapColors'
import type { RowProps } from './MomentRow'
import OfficialsTab from './OfficialsTab'
import PlacesTab from './PlacesTab'

/** Meetings listed before "Show all". */
const MEETINGS = 8

function Meetings({ moments, onMeeting }: { moments: readonly Moment[]; onMeeting: (id: number) => void }) {
  const [every, setEvery] = useState(false)
  const all = byMeeting(moments)
  if (all.length === 0) return null
  const shown = every ? all : all.slice(0, MEETINGS)
  return (
    <>
      <h3 className="mb-2 mt-5 text-[15px] font-bold text-white">{all.length === 1 ? 'The meeting with a decision' : `${all.length.toLocaleString('en-US')} meetings with a decision, newest first`}</h3>
      <ul aria-label="Meetings" className="m-0 flex list-none flex-col gap-2 p-0">
        {shown.map((m) => (
          <li key={m.id}>
            <button type="button" onClick={() => onMeeting(m.id)} data-testid="town-meeting" className="flex min-h-[52px] w-full items-center gap-2 rounded-lg border border-[#2c3a38] bg-[#16211f] px-3 py-2 text-left hover:bg-[#1d2b29]">
              <span className="min-w-0 flex-1">
                <span className="block text-[15px] font-semibold text-white">{formatDateOnly(m.date, CLIP_DATE) ?? 'No date'}</span>
                <span className="block text-[13px] text-stone-300">{[m.body, decisions(m.moments.length)].filter(Boolean).join(' · ')}</span>
              </span>
              <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-teal-300" />
            </button>
          </li>
        ))}
      </ul>
      {shown.length < all.length && (
        <button type="button" onClick={() => setEvery(true)} className="mt-3 min-h-[44px] w-full rounded-full border border-teal-300 px-4 text-[15px] font-bold text-teal-200 hover:bg-[#16211f]">
          Show all {all.length.toLocaleString('en-US')} meetings
        </button>
      )}
    </>
  )
}

export default function TownView({ tab, townId, town, theme, since, onMeeting, nothing, ...row }: RowProps & {
  tab: 'map' | 'officials'
  townId: string
  /** "Tuscaloosa, AL". */
  town: string
  theme: string | null
  since?: string
  onMeeting: (id: number) => void
  /** Said when no decision is left. */
  nothing: React.ReactNode
}) {
  const { data, isPending, isError, refetch } = useTownMap(townId, since)
  if (isPending) return <PanelSkeleton className={DARK_LOADING} what={town} minHeight={320} />
  if (isError) return <LoadError className="!text-stone-200" what={`the clips from ${town}`} onRetry={() => void refetch()} />
  const moments = (data?.moments ?? []).filter((m) => !theme || m.theme === theme)
  if (!data || moments.length === 0) return nothing
  if (tab === 'officials') return <OfficialsTab key={townId} data={{ moments, roster: data.roster }} town={town} across {...row} showPlace />
  return (
    <PlacesTab key={townId} data={{ moments, meeting: data }} town={town} {...row} showPlace>
      <Meetings key={`${theme}|${since}`} moments={moments} onMeeting={onMeeting} />
    </PlacesTab>
  )
}
