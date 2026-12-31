// "Officials" in the Topic map (#5525, #5623): who spoke on this meeting's decisions, as a picture of who spoke on the same ones,
// and the clips of the person or the line pressed. With fewer than two people named there is nothing to join, so it is a short
// list, and the town's own list of officials when we have one. Residents are never here. No vote is shown: the record hardly
// ever says how each person voted.
import { useEffect, useRef, useState } from 'react'
import { ChevronDown, ChevronRight, Landmark } from 'lucide-react'
import type { MeetingMap } from '../../../api/reelMap'
import { byOfficial, initials } from '../../../utils/reelMap'
import { decisions, fullName, officialWeb, shortName, type OfficialWeb as Web, type WebOffice, type WebPerson } from '../../../utils/officialWeb'
import { MomentList, type RowProps } from './MomentRow'
import OfficialWeb from './OfficialWeb'

const title = 'm-0 text-base font-bold text-white'
const note = 'm-0 text-[13px] leading-snug text-stone-300'
const AS_HEARD = 'Name as heard in the meeting; spelling may be wrong.'

function Face({ name, heard = false, small = false }: { name?: string | null; heard?: boolean; small?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`grid shrink-0 place-items-center rounded-full border-2 border-[#2dd4bf] bg-[linear-gradient(160deg,#17605a,#0d2f2c)] font-bold text-white ${heard ? 'border-dashed' : ''} ${small ? 'h-9 w-9 text-[13px]' : 'h-10 w-10 text-sm'}`}
    >
      {name ? initials(name) : <Landmark size={17} />}
    </span>
  )
}

/** A person or an office as one row to press. */
function Row({ person, onPick }: { person: WebPerson | WebOffice; onPick: (key: string) => void }) {
  const { key, name, role, heard, moments } = person
  return (
    <li>
      <button type="button" onClick={() => onPick(key)} data-testid="official-row" className="flex min-h-[52px] w-full items-center gap-3 rounded-lg border border-[#2c3a38] bg-[#16211f] px-3 py-1.5 text-left hover:bg-[#1d2b29]">
        <Face name={name} heard={heard} />
        <span className="min-w-0 flex-1 leading-snug">
          <span className="block text-[15px] font-bold text-white">{name ?? role}</span>
          {name && <span className="block text-[13px] text-stone-300">{role}</span>}
        </span>
        <span className="shrink-0 text-[13px] font-semibold text-teal-200">{decisions(moments.length)}</span>
        <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-stone-400" />
      </button>
    </li>
  )
}

interface Pick {
  /** A person, an office or a pair. */
  key: string | null
  /** Pressed in the picture, which stays in view; or in the list, where the keyboard goes to the new heading. */
  from: 'picture' | 'list'
}

/** What the picture's chosen person or pair is called, and how many decisions that is. */
function chosen(web: Web, key: string | null) {
  const tie = web.ties.find((t) => t.key === key)
  if (tie) return { tie, clips: tie.moments, words: `${shortName(tie.a)} and ${shortName(tie.b)}` }
  const one = [...web.ring, ...web.more, ...web.offices].find((p) => p.key === key)
  return one ? { one, clips: one.moments, words: one.name ? fullName(one as WebPerson) : one.role } : null
}

/** The clips of the one chosen, or everyone when no one is. */
export function Beside({ web, total, picked, onPick, ...row }: RowProps & { web: Web; total: number; picked: Pick; onPick: (picked: Pick) => void }) {
  const head = useRef<HTMLHeadingElement>(null)
  const first = useRef(true)
  useEffect(() => {
    if (!first.current && picked.from === 'list') {
      head.current?.focus({ preventScroll: true })
      head.current?.scrollIntoView?.({ block: picked.key ? 'start' : 'nearest' })
    }
    first.current = false
  }, [picked])
  const pick = (key: string | null) => onPick({ key, from: 'list' })
  const heading = (words: string) => <h4 ref={head} tabIndex={-1} aria-live="polite" className={`${title} scroll-mt-4 focus:outline-none`}>{words}</h4>
  const people = [...web.ring, ...web.more].sort((a, b) => b.moments.length - a.moments.length || a.name.localeCompare(b.name))
  const now = chosen(web, picked.key)
  if (!now) {
    return (
      <section aria-label="Everyone who spoke" data-testid="officials-beside">
        {heading('Press a person to see their clips')}
        <ul className="m-0 mt-2 flex list-none flex-col gap-1.5 p-0">{people.map((p) => <Row key={p.key} person={p} onPick={pick} />)}</ul>
        {web.offices.length > 0 && (
          <>
            <h4 className={`${title} !mt-5`}>Also on record, with no name</h4>
            <p className={note}>We heard the office but no name we can rely on. One line can be more than one person.</p>
            <ul className="m-0 mt-2 flex list-none flex-col gap-1.5 p-0">{web.offices.map((p) => <Row key={p.key} person={p} onPick={pick} />)}</ul>
          </>
        )}
      </section>
    )
  }
  const { tie, one, clips, words } = now
  const others = one ? web.ties.filter((t) => t.a.key === one.key || t.b.key === one.key).sort((a, b) => b.moments.length - a.moments.length) : []
  const says = tie
    ? [
        `Both spoke on ${clips.length === 1 ? 'this decision' : `these ${clips.length} decisions`}. That doesn’t mean they agreed.`,
        (tie.a.heard || tie.b.heard) && 'Names as heard in the meeting; spelling may be wrong.',
      ]
    : [
        one!.name && !one!.heard && `${one!.role}.`,
        `Spoke on ${clips.length} of ${decisions(total)}.`,
        one!.heard && AS_HEARD,
        !one!.name && 'The record gives no name we can rely on, so this can be more than one person.',
      ]
  return (
    <section aria-label={words} data-testid="officials-beside">
      <div className="flex items-start justify-between gap-3">
        {heading(words)}
        <button type="button" onClick={() => pick(null)} className="-my-2.5 inline-flex min-h-[44px] shrink-0 items-center text-[15px] font-bold text-teal-200 hover:underline">Show everyone</button>
      </div>
      <p className={note}>{says.filter(Boolean).join(' ')}</p>
      {others.length > 0 && (
        <>
          <h5 className="mb-1.5 mt-3 text-[13px] font-semibold text-stone-300">On the same decisions as</h5>
          <ul className="m-0 flex list-none flex-wrap gap-1.5 p-0">
            {others.map((t) => {
              const other = t.a.key === one!.key ? t.b : t.a
              return (
                <li key={t.key}>
                  <button
                    type="button"
                    onClick={() => pick(t.key)}
                    data-testid="official-pair"
                    aria-label={`${fullName(other)}: ${decisions(t.moments.length)} with ${shortName(one as WebPerson)}`}
                    className="inline-flex min-h-[44px] items-center gap-2 rounded-full bg-[#1d2b29] px-3.5 text-sm font-bold text-white hover:bg-[#29403c]"
                  >
                    {shortName(other)}<span className="tabular-nums text-teal-200">{t.moments.length}</span>
                  </button>
                </li>
              )
            })}
          </ul>
        </>
      )}
      <div className="mt-3"><MomentList clips={clips} label={tie ? `Decisions ${words} both spoke on` : `Decisions on record for ${words}`} {...row} /></div>
    </section>
  )
}

type Props = RowProps & {
  data: { moments: MeetingMap['moments']; roster: MeetingMap['roster'] }
  town: string
  /** The clips are from all the town's meetings (#5710), not one. */
  across?: boolean
}

/** Fewer than two people named: the clips under each, then the town's own list when we have one. */
function ShortList({ data, town, across, ...row }: Props) {
  const people = byOfficial(data.moments)
  if (people.length === 0 && data.roster.length === 0) {
    return <p className="text-[15px] text-stone-200">The record of these clips doesn’t say which officials spoke, and we have no list of {town}’s officials yet.</p>
  }
  return (
    <>
      {people.length > 0 && (
        <>
          <h3 className={title}>On record for these decisions</h3>
          <p className={`${note} !mt-1`}>An AI read who spoke from the captions, and it can mishear a name. This shows who spoke, not how anyone voted.</p>
          <ul className="m-0 mt-4 flex list-none flex-col gap-5 p-0">
            {people.map((p) => (
              <li key={`${p.name ?? ''}|${p.role}`} data-testid="map-official">
                <div className="flex items-center gap-3">
                  <Face name={p.name} heard={p.heard} />
                  <div className="min-w-0 leading-snug">
                    <p className="m-0 text-base font-bold text-white">{p.name ?? p.role}</p>
                    <p className={note}>{p.name ? p.role : 'No name we can rely on'}{p.heard && `. ${AS_HEARD}`}</p>
                  </div>
                </div>
                <div className="mt-2"><MomentList clips={p.moments} label={`Decisions on record for ${p.name ? fullName({ ...p, name: p.name }) : p.role}`} {...row} /></div>
              </li>
            ))}
          </ul>
        </>
      )}
      {data.roster.length > 0 && (
        <>
          <h3 className={`${title}${people.length > 0 ? ' !mt-8' : ''}`}>{town}’s officials today</h3>
          <p className={`${note} !mt-1`}>
            {people.length === 0 && 'The record of these clips doesn’t say which officials spoke. '}
            These are the officials we have on record for {town} now. They may not have been at {across ? 'these meetings' : 'this meeting'}.
          </p>
          <ul className="m-0 mt-3 grid list-none grid-cols-[repeat(auto-fill,minmax(160px,1fr))] gap-2 p-0" data-testid="map-roster">
            {data.roster.map((p) => (
              <li key={p.name} className="flex items-center gap-2.5 rounded-lg border border-[#2c3a38] bg-[#16211f] px-2.5 py-2">
                <Face name={p.name} small />
                <span className="min-w-0 leading-tight">
                  <span className="block text-sm font-bold text-white">{p.name}</span>
                  <span className="block text-[13px] text-stone-300">{p.role}</span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}

export default function OfficialsTab({ data, town, across = false, ...row }: Props) {
  const web = officialWeb(data.moments)
  const [picked, setPicked] = useState<Pick>({ key: null, from: 'picture' })
  const now = chosen(web, picked.key)
  if (web.ring.length < 2) return <ShortList data={data} town={town} across={across} {...row} />
  return (
    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_340px]">
      <div className="min-w-0">
        <OfficialWeb web={web} total={data.moments.length} picked={picked.key} onPick={(key) => setPicked({ key, from: 'picture' })} />
        <p className={`${note} !mt-3`}>
          A line isn’t a vote, and it doesn’t mean two people agreed.
          {web.more.length > 0 && ` The picture has the ${web.ring.length} who spoke on the most decisions; the list has everyone.`}
        </p>
        <details className="text-[13px] leading-snug text-stone-300">
          <summary className="flex min-h-[44px] cursor-pointer items-center font-semibold text-teal-200">How we know who spoke</summary>
          An AI read who spoke on each decision from the meeting’s captions. It can miss someone or mishear a name. A solid ring means the name is on our list of {town}’s officials. Residents who spoke are never shown here. We don’t show votes, because the record hardly ever says how each person voted.
        </details>
        {now && picked.from === 'picture' && (
          // The clips are under the picture here: this says who was pressed without moving the picture away.
          <button type="button" onClick={() => setPicked({ ...picked, from: 'list' })} data-testid="official-clips" className="sticky bottom-0 z-10 flex min-h-[48px] w-full items-center justify-between gap-3 rounded-full bg-[#fcd34d] px-5 text-left text-[15px] font-bold leading-tight text-stone-900 shadow-[0_0_0_6px_#0f1716] xl:hidden">
            <span>{now.words}</span>
            <span className="inline-flex shrink-0 items-center gap-1">{now.clips.length === 1 ? 'See the clip' : `See ${now.clips.length} clips`}<ChevronDown size={18} aria-hidden="true" /></span>
          </button>
        )}
      </div>
      <Beside web={web} total={data.moments.length} picked={picked} onPick={setPicked} {...row} />
    </div>
  )
}
