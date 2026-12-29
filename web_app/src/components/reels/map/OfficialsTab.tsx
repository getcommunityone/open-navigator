// "Officials" in the Topic map (#5525): the public officials the clips' records name, each with their moments. Residents
// are never listed. No vote is shown: the record doesn't say how each person voted.
import type { MeetingMap } from '../../../api/reelMap'
import { byOfficial, initials } from '../../../utils/reelMap'
import { MomentList, type RowProps } from './MomentRow'

function Person({ name, role }: { name: string; role?: string | null }) {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-[#134e4a] text-[15px] font-bold text-teal-100" aria-hidden="true">{initials(name)}</span>
      <div className="min-w-0">
        <p className="text-base font-bold leading-snug text-white">{name}</p>
        {role && <p className="text-sm leading-snug text-stone-300">{role}</p>}
      </div>
    </div>
  )
}

export default function OfficialsTab({ data, town, ...row }: RowProps & { data: MeetingMap; town: string }) {
  const people = byOfficial(data.moments)
  if (people.length > 0) {
    return (
      <>
        <h3 className="text-base font-bold text-white">Officials named in these clips</h3>
        <p className="mb-4 mt-1 text-[13px] leading-snug text-stone-300">
          An AI reading of the captions found these names, and it can mishear one. This shows who came up, not how anyone voted. Check the recording.
        </p>
        <ul className="m-0 flex list-none flex-col gap-5 p-0">
          {people.map((p) => (
            <li key={`${p.name}|${p.role}`} data-testid="map-official">
              <Person name={p.name} role={p.role} />
              <div className="mt-2"><MomentList clips={p.moments} label={`Moments that name ${p.name}`} {...row} /></div>
            </li>
          ))}
        </ul>
      </>
    )
  }
  if (data.roster.length > 0) {
    return (
      <>
        <h3 className="text-base font-bold text-white">{town}’s officials today</h3>
        <p className="mb-4 mt-1 text-[13px] leading-snug text-stone-300">
          The record of these clips doesn’t name who took part. These are the officials we have on record for {town} now, and they may not have been at this meeting.
        </p>
        <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2" data-testid="map-roster">
          {data.roster.map((p) => <li key={p.name}><Person {...p} /></li>)}
        </ul>
      </>
    )
  }
  return <p className="text-[15px] text-stone-200">The record of these clips doesn’t name any officials, and we have no list of {town}’s officials yet.</p>
}
