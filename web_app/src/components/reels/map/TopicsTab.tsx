// "Topics" in the Topic map (#5525): this meeting's themes as circles, and the clips of the one the reader picks.
import { useState } from 'react'
import type { MeetingMap } from '../../../api/reelMap'
import { byTheme } from '../../../utils/reelMap'
import { MomentList, type RowProps } from './MomentRow'
import ThemeBubbles from './ThemeBubbles'

export default function TopicsTab({ data, ...row }: RowProps & { data: MeetingMap }) {
  const themes = byTheme(data.moments)
  const own = themes.find((t) => t.moments.some((m) => m.event_decision_id === row.currentId))
  const [picked, setPicked] = useState<string | null>(null)
  if (themes.length === 0) return <p className="text-[15px] text-stone-200">No topics are on record for this meeting’s clips.</p>
  const open = themes.find((t) => t.theme === picked) ?? own ?? themes[0]!
  return (
    <>
      <ThemeBubbles themes={themes.map((t) => ({ ...t, count: t.moments.length }))} total={data.moments.length} picked={open.theme} onPick={setPicked} />
      <h4 className="mb-2 mt-5 text-[15px] font-bold text-white">{open.label}</h4>
      <MomentList clips={open.moments} label={`Moments on ${open.label}`} note={null} {...row} />
    </>
  )
}
