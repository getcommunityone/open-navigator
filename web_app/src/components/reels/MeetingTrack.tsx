// One meeting as a line of numbered marks (#5590), one at each moment's time: beside the clip on a computer, and in the
// Topic map's "Jump to a moment" on a phone. Pressing a mark plays its moment. Marks that would cover each other are moved
// apart, and a thin line joins each to its own time. Nothing is drawn for one moment, or when a time can't be right.
import ChartFrame from '../chart/ChartFrame'
import { useChartWidth } from '../stance/useChartWidth'
import { formatTimestamp } from '../../lib/timestamp'
import { layTrack, trackEnd, trackTicks, trackTitle, type NumberedMoment } from '../../utils/meetingTrack'
import type { Reel } from '../../utils/reels'
import { DARK_FRAME, MARK, MARK_CURRENT, MARK_LINE } from './map/mapColors'

/** What a finger needs, and what a pointer does: the whole square is pressed, the circle in it is drawn. */
const TOUCH = { size: 44, circle: 28 }
const POINTER = { size: 31, circle: 28 }
const STEM = 14

export default function MeetingTrack({ moments, currentId, onPlay, touch = false, lead, current = 'The clip on screen', className }: {
  moments: readonly NumberedMoment[]
  currentId: string
  onPlay: (reel: Reel) => void
  /** Marks a finger can press. */
  touch?: boolean
  /** What the title starts with, such as "Jump to a moment". */
  lead?: string
  /** What the bright mark is, in the key. */
  current?: string
  className?: string
}) {
  const { ref, width } = useChartWidth<HTMLDivElement>(326)
  const end = trackEnd(moments)
  if (end === null) return null
  const { size, circle } = touch ? TOUCH : POINTER
  const { rows, marks } = layTrack(moments, end, size, width)
  const line = rows * size + STEM
  const ticks = trackTicks(end, width)
  const here = marks.some((m) => m.reel.id === currentId)
  return (
    <ChartFrame
      title={trackTitle(moments, lead)}
      titleAs="h3"
      legend={[
        ...(here ? [{ key: 'on', label: current, color: MARK_CURRENT, shape: 'dot' as const }] : []),
        { key: 'other', label: here ? 'Another moment' : 'A moment we have as a clip', color: MARK, shape: 'dot' },
      ]}
      {...DARK_FRAME}
      className={className}
    >
      <div ref={ref} className="relative" style={{ height: line + 22 }} data-testid="meeting-track">
        <svg width={width} height={line + 6} className="absolute left-0 top-0" aria-hidden="true">
          <path d={`M0 ${line}H${width}M0.5 ${line - 5}v10M${width - 0.5} ${line - 5}v10${ticks.map((t) => `M${(t / end) * width} ${line}v5`).join('')}`} stroke={MARK_LINE} fill="none" />
          {marks.map((m) => {
            const on = m.reel.id === currentId
            const foot = (m.row + 1) * size - (size - circle) / 2
            return <path key={m.reel.id} d={`M${m.x} ${foot}L${m.at} ${line}`} stroke={on ? MARK_CURRENT : MARK_LINE} strokeWidth={on ? 2 : 1} />
          })}
        </svg>
        {marks.map((m) => {
          const on = m.reel.id === currentId
          return (
            <button
              key={m.reel.id}
              type="button"
              onClick={() => onPlay(m.reel)}
              aria-current={on ? 'true' : undefined}
              aria-label={`Moment ${m.n}, ${formatTimestamp(m.reel.start)}: ${m.reel.headline}`}
              title={`${formatTimestamp(m.reel.start)} · ${m.reel.headline}`}
              data-testid="track-mark"
              className="group absolute grid place-items-center rounded-full"
              style={{ left: m.x - size / 2, top: m.row * size, width: size, height: size }}
            >
              <span
                className="grid place-items-center rounded-full border-2 border-stone-950 text-sm font-bold tabular-nums text-stone-900 group-hover:outline group-hover:outline-2 group-hover:outline-white"
                style={{ width: circle, height: circle, borderRadius: 9999, background: on ? MARK_CURRENT : MARK }}
              >
                {m.n}
              </span>
            </button>
          )
        })}
        <div className="absolute inset-x-0 bottom-0 text-[13px] leading-none tabular-nums text-stone-300" aria-hidden="true">
          <span className="absolute bottom-0 left-0">0:00</span>
          {ticks.map((t) => (
            <span key={t} className="absolute bottom-0 -translate-x-1/2" style={{ left: `${(t / end) * 100}%` }}>{formatTimestamp(t)}</span>
          ))}
          <span className="absolute bottom-0 right-0">{formatTimestamp(end)}</span>
        </div>
      </div>
      <p className="mb-0 mt-1.5 text-[13px] leading-snug text-stone-300">From 0:00 to the end of the last clip, not of the meeting.</p>
    </ChartFrame>
  )
}
