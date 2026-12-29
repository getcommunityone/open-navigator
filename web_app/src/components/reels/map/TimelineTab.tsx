// "Timeline" in the Topic map (#5525): the meeting's clips in the order they happened.
import type { MeetingMap } from '../../../api/reelMap'
import { moments } from '../../../utils/reelMap'
import { MomentList, type RowProps } from './MomentRow'

export default function TimelineTab({ data, ...row }: RowProps & { data: MeetingMap }) {
  return (
    <>
      <h3 className="text-base font-bold text-white">Meeting timeline</h3>
      <p className="mb-3 mt-1 text-[13px] text-stone-300">{moments(data.moments.length)} we have as clips, in the order they happened.</p>
      <MomentList clips={data.moments} label="Meeting timeline" still {...row} />
    </>
  )
}
