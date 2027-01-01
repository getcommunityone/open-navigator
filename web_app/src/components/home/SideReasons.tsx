import { useState } from 'react'
import HowCalculated from '../stance/HowCalculated'
import type { ReasonLine, ReasonSide, SideReasonsView } from './sideReasons'

function PeopleList({ people }: { people: ReasonLine['people'] }) {
  return (
    <ul className="m-0 mt-1 list-none space-y-1 p-0">
      {people.map((p) => (
        <li key={p.key} data-reason-person="">
          {p.personHref ? (
            <a
              className="font-medium text-teal-800 underline hover:text-teal-950"
              href={p.personHref}
              data-reason-person-link=""
            >
              {p.name}
            </a>
          ) : p.role === 'applicant' && p.organizationHref ? (
            <a
              className="font-medium text-teal-800 underline hover:text-teal-950"
              href={p.organizationHref}
              data-reason-org-link=""
            >
              {p.name}
            </a>
          ) : (
            <span className="font-medium text-stone-800">{p.name}</span>
          )}
          {p.role === 'applicant' && p.organization && p.organizationRole ? (
            <span className="text-stone-600"> ({p.organizationRole})</span>
          ) : null}
          {p.role === 'resident' && p.organization ? (
            <span className="text-stone-600">
              {' · '}
              {p.organizationHref ? (
                <a
                  className="underline hover:text-stone-900"
                  href={p.organizationHref}
                  data-reason-org-link=""
                >
                  {p.organization}
                </a>
              ) : (
                <span>{p.organization}</span>
              )}
              {p.organizationRole ? ` (${p.organizationRole})` : null}
            </span>
          ) : null}
          {p.place ? <span className="text-stone-600"> · {p.place}</span> : null}
          {p.quote ? (
            <q className="block line-clamp-3" title={p.quote}>
              {p.quote}
            </q>
          ) : null}
          {p.href ? (
            <a className="underline" href={p.href} data-reason-watch="">
              Watch video
            </a>
          ) : null}
        </li>
      ))}
    </ul>
  )
}

function Card({ line, voice = 'resident', color }: { line: ReasonLine; voice?: 'resident' | 'official' | 'applicant'; color: string }) {
  const [hovered, setHovered] = useState(false)
  const [open, setOpen] = useState(false)
  const hasPeople = line.people.length > 0
  return (
    <li
      className="relative rounded-md border border-stone-200 bg-white px-2 py-1.5 text-sm leading-snug text-stone-800"
      style={{ borderLeft: `4px solid ${color}` }}
      data-reason={line.key}
      data-voice={voice}
      data-judgment={line.isJudgment ? '' : undefined}
      onMouseEnter={hasPeople ? () => setHovered(true) : undefined}
      onMouseLeave={hasPeople ? () => setHovered(false) : undefined}
      onFocus={hasPeople ? () => setHovered(true) : undefined}
      onBlur={hasPeople ? (e) => { if (!e.currentTarget.contains(e.relatedTarget)) setHovered(false) } : undefined}
    >
      {voice === 'official' ? (
        <span className="mr-1.5 inline-block rounded bg-teal-50 px-1.5 py-0.5 text-[11px] font-semibold text-teal-900">
          {line.speakers === 1 ? 'Official' : 'Officials'}
        </span>
      ) : voice === 'applicant' ? (
        <span className="mr-1.5 inline-block rounded bg-stone-100 px-1.5 py-0.5 text-[11px] font-semibold text-stone-700">
          Applicant
        </span>
      ) : null}
      {line.frame ? (
        <span className="block text-[11px] text-stone-500" data-reason-frame="">
          {line.frame}
        </span>
      ) : null}
      <span className="block font-semibold text-stone-900" data-reason-text="">
        {line.text}
      </span>
      {line.cause ? (
        <span className="block text-xs text-stone-700" data-reason-cause="">
          {line.cause}
        </span>
      ) : null}
      {hasPeople ? (
        <>
          <details
            className="mt-0.5 text-xs text-stone-700"
            data-reason-people=""
            onToggle={(e) => setOpen(e.currentTarget.open)}
          >
            <summary className="cursor-pointer list-none text-stone-600 hover:text-stone-900" data-reason-who="">
              {line.who} <span aria-hidden="true">→</span>
              <span className="sr-only"> Show who said it</span>
            </summary>
            <PeopleList people={line.people} />
          </details>
          {hovered && !open ? (
            <div
              role="tooltip"
              className="absolute left-0 right-0 top-full z-20 mt-1 rounded-md border border-stone-300 bg-white p-2.5 text-xs text-stone-700 shadow-lg"
              data-reason-hover-speakers=""
            >
              <p className="m-0 font-semibold text-stone-900">{line.who}</p>
              <PeopleList people={line.people} />
            </div>
          ) : null}
        </>
      ) : line.who ? (
        <span className="mt-0.5 block text-xs text-stone-600" data-reason-who="">
          {line.who}
        </span>
      ) : null}
    </li>
  )
}

function Side({ s }: { s: ReasonSide }) {
  return (
    <div className="mt-1.5 first:mt-0" data-reason-side={s.side}>
      <p className="m-0 flex items-center gap-1.5 text-sm font-bold leading-snug" style={{ color: s.color }} data-swatch={s.color}>
        <span aria-hidden="true" className="inline-block h-3 w-3 shrink-0 rounded-sm" style={{ background: s.color }} />
        {s.heading}
      </p>
      {s.lines.length || s.official.length || s.applicant.length ? (
        <ul className="m-0 mt-1 list-none space-y-1 p-0">
          {s.lines.map((l) => (
            <Card key={l.key} line={l} color={s.color} />
          ))}
          {s.official.map((l) => (
            <Card key={`official-${l.key}`} line={l} voice="official" color={s.color} />
          ))}
          {s.applicant.map((l) => (
            <Card key={`applicant-${l.key}`} line={l} voice="applicant" color={s.color} />
          ))}
        </ul>
      ) : (
        <p className="m-0 mt-0.5 text-sm text-stone-700" data-reason-empty="">
          {s.empty}
        </p>
      )}
      {s.noReason ? (
        <p className="m-0 mt-0.5 text-xs text-stone-600" data-reason-none="">
          {s.noReason}
        </p>
      ) : null}
    </div>
  )
}

/**
 * #3566, #3595: why people were against and for the question shown, as For / Against cards
 * (web_docs/docs/development/frame-analysis.md). The topic's problem statement and the question sit above. Against is red and
 * For is green. Each card is one reason 2 or more people gave: its sentence is the group's moral judgment in plain words (the
 * reason list's own words when no judgment is served), the cause in smaller text, then "Name · Place · and N others →", which
 * opens the people with their own checked quotes and a Watch video link. Hovering or focusing the card also previews the
 * speakers without requiring a click (#5055). The applicant and people speaking for them have their own cards. How the cards
 * are made, what is left out and the list version are behind the ⓘ.
 */
export default function SideReasons({ view, compact = false }: { view: SideReasonsView | null | undefined; compact?: boolean }) {
  if (!view) return null
  return (
    <div className={`mt-2 border-t border-stone-200 pt-1.5 ${compact ? 'max-w-[22rem]' : ''}`} data-side-reasons="">
      {view.problem ? (
        <p className="m-0 text-xs text-stone-700" data-reasons-problem="">
          <span className="font-semibold text-stone-900">Problem: </span>
          {view.problem}
        </p>
      ) : null}
      {view.question ? (
        <p className="m-0 mb-1 text-xs text-stone-700" data-reasons-question="">
          <span className="font-semibold text-stone-900">Question: </span>
          {view.question}
        </p>
      ) : null}
      {view.sections.length > 0
        ? view.sections.map((sec) => (
            <section key={sec.context} className="mt-2 first:mt-0" data-decision-context={sec.context}>
              <h4 className="m-0 mb-1 text-xs font-semibold text-stone-700">{sec.heading}</h4>
              {sec.sides.map((s) => (
                <Side key={s.side} s={s} />
              ))}
            </section>
          ))
        : view.sides.map((s) => <Side key={s.side} s={s} />)}
      <p className="m-0 mt-1 text-xs text-stone-600" data-reasons-info="">
        How these cards are made <HowCalculated caption={{ basis: view.basis }} />
      </p>
    </div>
  )
}
