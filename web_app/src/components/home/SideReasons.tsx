import HowCalculated from '../stance/HowCalculated'
import type { ReasonLine, SideReasonsView } from './sideReasons'

function Line({ line, applicant }: { line: ReasonLine; applicant?: boolean }) {
  return (
    <li className="text-sm leading-snug text-stone-800" data-reason={line.key} data-voice={applicant ? 'applicant' : 'resident'}>
      <span className="font-semibold">{applicant ? `The applicant said: ${line.label.charAt(0).toLowerCase()}${line.label.slice(1)}` : line.label}</span>
      <span className="text-stone-600"> · {line.speakers.toLocaleString('en-US')} people</span>
      {line.quote ? (
        <span className="block text-xs text-stone-700">
          <q className="line-clamp-2" title={line.quote}>{line.quote}</q>
          {line.speaker ? <span className="text-stone-600"> — {line.speaker}</span> : null}
          {line.href ? (
            <>
              {' · '}
              <a className="underline" href={line.href} data-reason-watch="">
                Watch video
              </a>
            </>
          ) : null}
        </span>
      ) : null}
    </li>
  )
}

/**
 * #3566: "Why people were against / for", the reasons residents gave on each side of the question shown: the top 4 per side
 * with 2 or more people, in the reason list's own words, plain counts, one checked quote each ("First L." for a resident)
 * and a Watch video link to our meeting page at the quoted second. The applicant and people speaking for them sit on their
 * own line. What is left out (no reason, a reason off the list) and the list version are behind the ⓘ.
 */
export default function SideReasons({ view, compact = false }: { view: SideReasonsView | null | undefined; compact?: boolean }) {
  if (!view) return null
  return (
    <div className={`mt-2 border-t border-stone-200 pt-1.5 ${compact ? 'max-w-[22rem]' : ''}`} data-side-reasons="">
      {view.sides.map((s) => (
        <div key={s.side} className="mt-1 first:mt-0" data-reason-side={s.side}>
          <p className="m-0 flex items-center gap-1.5 text-sm font-semibold leading-snug text-stone-900">
            <span aria-hidden="true" className="inline-block h-3 w-3 shrink-0 rounded-sm" style={{ background: s.color }} data-swatch={s.color} />
            {s.heading}
          </p>
          {s.lines.length || s.applicant.length ? (
            <ul className="m-0 mt-1 list-none space-y-1 p-0">
              {s.lines.map((l) => (
                <Line key={l.key} line={l} />
              ))}
              {s.applicant.map((l) => (
                <Line key={`applicant-${l.key}`} line={l} applicant />
              ))}
            </ul>
          ) : (
            <p className="m-0 mt-0.5 text-sm text-stone-700" data-reason-empty="">
              {s.empty}
            </p>
          )}
        </div>
      ))}
      <p className="m-0 mt-1 text-xs text-stone-600" data-reasons-info="">
        How reasons are tagged <HowCalculated caption={{ basis: view.basis }} />
      </p>
    </div>
  )
}
