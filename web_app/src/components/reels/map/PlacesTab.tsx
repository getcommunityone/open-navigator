// "Map" in the Topic map (#5525): the addresses this meeting's clips name, as numbered pins with the same numbers in the
// list. Only a business or public place we could put inside the town gets a pin; the API leaves out any address that could
// be a home. With no pin the map shows the town, and says that is all it shows. On a computer the timeline beside it lists
// every moment, so a place gives only its moments' times and nothing is listed twice (#5590).
import { lazy, Suspense, useCallback, useMemo, useState } from 'react'
import ChartFrame, { type LegendItem } from '../../chart/ChartFrame'
import PanelSkeleton from '../../loading/PanelSkeleton'
import type { MeetingMap, Moment } from '../../../api/reelMap'
import { formatTimestamp } from '../../../lib/timestamp'
import { byPlace, type MapPin } from '../../../utils/reelMap'
import { reelFromClip } from '../../../utils/reels'
import { DARK_FRAME, PIN_COLOR, PIN_CURRENT } from './mapColors'
import MomentRow, { MomentList, type RowProps } from './MomentRow'

const StreetMap = lazy(() => import('./StreetMap'))
const h3 = 'mb-2 mt-5 text-[15px] font-bold text-white'

/** A place's moments as times to press. */
function Times({ clips, label, currentId, onPlay }: RowProps & { clips: readonly Moment[]; label: string }) {
  return (
    <ul aria-label={label} className="m-0 flex list-none flex-wrap gap-2 p-0">
      {clips.flatMap((m) => {
        const r = reelFromClip(m)
        if (!r) return []
        const on = r.id === currentId
        return [
          <li key={r.id}>
            <button type="button" onClick={() => onPlay(r)} aria-current={on ? 'true' : undefined} aria-label={`${formatTimestamp(r.start)}: ${r.headline}`} className={`min-h-[44px] rounded-full px-4 text-[15px] font-bold tabular-nums ${on ? 'bg-[#fcd34d] text-stone-900' : 'bg-[#1d2b29] text-teal-200 hover:bg-[#29403c]'}`}>
              {formatTimestamp(r.start)}
            </button>
          </li>,
        ]
      })}
    </ul>
  )
}

export default function PlacesTab({ data, town, listed = false, children, ...row }: RowProps & {
  data: Pick<MeetingMap, 'moments'> & { meeting: Pick<MeetingMap['meeting'], 'latitude' | 'longitude'> }
  town: string
  /** Every moment is already listed beside this tab. */
  listed?: boolean
  /** A town's meetings (#5710), instead of a list of every moment with no address. */
  children?: React.ReactNode
}) {
  const { pins, unmapped, others } = useMemo(() => byPlace(data.moments), [data])
  const [picked, setPicked] = useState<number | null>(null)
  const pick = useCallback((pin: MapPin) => {
    setPicked(pin.n)
    document.getElementById(`map-place-${pin.n}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [])
  const { latitude, longitude } = data.meeting
  const townAt = useMemo(() => (latitude != null && longitude != null ? ([latitude, longitude] as const) : null), [latitude, longitude])
  const here = pins.some((p) => p.moments.some((m) => m.event_decision_id === row.currentId))
  const drawn = pins.length > 0
  const legend: LegendItem[] = [
    { key: 'pin', label: drawn ? 'A place named in a clip, numbered as in the list' : 'The town, not the place of a decision', color: PIN_COLOR, shape: 'dot' },
    ...(here ? [{ key: 'here', label: 'The clip you were on', color: PIN_CURRENT, shape: 'dot' as const }] : []),
  ]
  return (
    <>
      {(drawn || townAt) && (
        <ChartFrame
          title={drawn ? `${pins.length === 1 ? 'One place' : `${pins.length} places`} in ${town} came up in these clips` : children ? `Where ${town} is` : `This meeting is from ${town}`}
          titleAs="h3"
          legend={legend}
          {...DARK_FRAME}
        >
          <Suspense fallback={<PanelSkeleton what="the map" minHeight={240} />}>
            <StreetMap pins={pins} currentId={row.currentId} town={town} townAt={townAt} onPick={pick} />
          </Suspense>
        </ChartFrame>
      )}
      {!drawn && (
        <p className="mt-3 text-[15px] text-stone-200" data-testid="map-no-pins">
          {unmapped.length > 0 ? 'We couldn’t put the places these clips name on the map.' : 'We have no address we can show for these clips. We leave out any that could be a home.'}
        </p>
      )}
      {drawn && (
        <>
          <p className="mt-2 text-[13px] text-stone-300">Locations are approximate. Press a pin to find it in the list.</p>
          <ol className="m-0 mt-3 flex list-none flex-col gap-4 p-0">
            {pins.map((p) => (
              <li key={p.n} id={`map-place-${p.n}`} className={`scroll-mt-4 rounded-lg ${picked === p.n ? 'outline outline-2 outline-offset-4 outline-amber-300' : ''}`}>
                <p className="mb-1.5 flex items-center gap-2 text-[15px] font-bold text-white">
                  <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-[#0f766e] text-sm">{p.n}</span>{p.label}
                </p>
                {listed ? (
                  <Times clips={p.moments} label={`Moments at ${p.label}`} {...row} />
                ) : (
                  <MomentList clips={p.moments} label={`Moments at ${p.label}`} {...row} />
                )}
              </li>
            ))}
          </ol>
        </>
      )}
      {unmapped.length > 0 && (
        <>
          <h3 className={h3}>Named, but not on the map</h3>
          <ul className="m-0 flex list-none flex-col gap-2 p-0">
            {unmapped.map((m) =>
              listed ? (
                <li key={m.event_decision_id} className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-[15px] font-semibold text-white">
                  {m.place?.label}
                  <Times clips={[m]} label={`Moment that names ${m.place?.label}`} {...row} />
                </li>
              ) : (
                <MomentRow key={m.event_decision_id} clip={m} note={m.place?.label} {...row} />
              ),
            )}
          </ul>
        </>
      )}
      {children}
      {others.length > 0 && !listed && !children && (
        <>
          <h3 className={h3}>{pins.length + unmapped.length > 0 ? 'Other moments' : 'This meeting’s moments'}</h3>
          <MomentList clips={others} label="Moments with no address on record" {...row} />
        </>
      )}
    </>
  )
}
