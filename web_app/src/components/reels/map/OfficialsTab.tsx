// "Officials" in the Topic map (#5525): who the record of each clip's decision names, by office, with the moments. A person
// is named only when the office and the name match the town's own list, because captions mishear names. Residents are never
// listed. No vote is shown: the record doesn't say how each person voted.
import { Landmark } from 'lucide-react'
import type { MeetingMap } from '../../../api/reelMap'
import { byOfficial, initials } from '../../../utils/reelMap'
import { MomentList, type RowProps } from './MomentRow'

function Person({ name, role }: { name?: string | null; role: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-[#134e4a] text-[15px] font-bold text-teal-100" aria-hidden="true">{name ? initials(name) : <Landmark size={20} />}</span>
      <div className="min-w-0">
        <p className="text-base font-bold leading-snug text-white">{name ?? role}</p>
        {name && <p className="text-sm leading-snug text-stone-300">{role}</p>}
      </div>
    </div>
  )
}

const title = 'text-base font-bold text-white'
const note = 'mb-4 mt-1 text-[13px] leading-snug text-stone-300'

export default function OfficialsTab({ data, town, ...row }: RowProps & { data: MeetingMap; town: string }) {
  const people = byOfficial(data.moments)
  return (
    <>
      {people.length > 0 && (
        <>
          <h3 className={title}>Officials the record names on these decisions</h3>
          <p className={note}>
            An AI reading of the captions found them, and it can mishear a name. So we name a person only when our list of {town}’s officials has them, and give the office for the rest. This shows who came up, not how anyone voted.
          </p>
          <ul className="m-0 flex list-none flex-col gap-5 p-0">
            {people.map((p) => (
              <li key={`${p.name ?? ''}|${p.role}`} data-testid="map-official">
                <Person name={p.name} role={p.role} />
                <div className="mt-2"><MomentList clips={p.moments} label={`Decisions that name ${p.name ?? `the office: ${p.role}`}`} {...row} /></div>
              </li>
            ))}
          </ul>
        </>
      )}
      {data.roster.length > 0 && (
        <>
          <h3 className={`${title}${people.length > 0 ? ' mt-8' : ''}`}>{town}’s officials today</h3>
          <p className={note}>
            {people.length === 0 && 'We couldn’t confirm which officials took part from the record of these clips. '}
            These are the officials we have on record for {town} now. They may not have been at this meeting.
          </p>
          <ul className="m-0 grid list-none gap-3 p-0 sm:grid-cols-2" data-testid="map-roster">
            {data.roster.map((p) => <li key={p.name}><Person {...p} /></li>)}
          </ul>
        </>
      )}
      {people.length === 0 && data.roster.length === 0 && (
        <p className="text-[15px] text-stone-200">We couldn’t confirm which officials took part from the record of these clips, and we have no list of {town}’s officials yet.</p>
      )}
    </>
  )
}
