import { NO_SIDE_LINE, peopleSideLabel, spokeList, spokeQuotes, type SidesKpi, type SpokeSide } from './questionReads'
import HowCalculated from '../stance/HowCalculated'
import SideReasons from './SideReasons'

const fmt = (n: number | null) => (n == null ? '—' : n.toLocaleString('en-US'))

/** The question the row counts, on top (#3497); none on the votes or divergence rows. */
function QuestionLine({ sides }: { sides: SidesKpi }) {
  if (!sides.question || sides.cells) return null
  return (
    <p className="m-0 mb-1 line-clamp-2 text-sm font-semibold leading-snug text-stone-900" data-sides-question="" title={sides.question}>
      {sides.question}
    </p>
  )
}

/** #3497: the two counts as one thin bar, "for" first as in the counts; nothing when no one took a side or a count is missing. */
function SidesBar({ sides }: { sides: SidesKpi }) {
  const f = sides.speakersFor
  const a = sides.speakersAgainst
  if (sides.cells || !sides.read || f == null || a == null || f + a <= 0) return null
  const pct = (n: number) => `${((n / (f + a)) * 100).toFixed(1)}%`
  return (
    <div aria-hidden="true" className="mt-1.5 flex h-2 overflow-hidden rounded-full bg-stone-100" data-sides-bar="">
      {f > 0 ? <span className="h-full" style={{ width: pct(f), background: sides.forColor }} data-bar="for" /> : null}
      {a > 0 ? <span className="h-full" style={{ width: pct(a), background: sides.againstColor }} data-bar="against" /> : null}
    </div>
  )
}

/**
 * #3179: the left column's sides row, under the meeting counts. #3286: the people who spoke for and against the question shown, from the
 * reads' speaker counts (the meeting counts are behind the ⓘ). Was: the meetings where the public took a side, each with the map's own swatch, for the place in scope or the one pointed at. The
 * three cells sit in the same three columns as the counts above and the rows below, so the column reads as one grid. A
 * place with no meeting read shows "—" (never 0); under All questions the caller passes null and nothing is drawn.
 *
 * #3307 (owner, 11 Dec 2026: "48 and 10 should have drilldown and filter the map on right"): on the Comments layer with one
 * question (the row carries a `spokeControl`; `spoke` and `onSpoke` override it), the two counts are buttons with aria-pressed.
 * Pressing one filters the map to where people spoke that way and lists a few of those checked quotes under the row, with an
 * honest line on how many that is. The votes and divergence rows (`cells`) and All questions have no toggle.
 *
 * #3497 (owner, 13 Dec 2026: "combine the best features of these sidebars"): the question itself sits on top in plain words
 * (so "5 want it here" says what "it" is), and a thin bar of the two counts follows them, in the map's own colours. The
 * swatches on the counts are the bar's key. The bar shows only when someone took a side (no colour without data).
 */
export default function SidesKpiRow({ sides, spoke: spokeProp, onSpoke: onSpokeProp }: { sides: SidesKpi | null | undefined; spoke?: SpokeSide | null; onSpoke?: (next: SpokeSide | null) => void }) {
  if (!sides) return null
  const ctl = sides.spokeControl
  const onSpoke = onSpokeProp ?? ctl?.onSpoke
  const spoke = spokeProp !== undefined ? spokeProp : (ctl?.spoke ?? null)
  const toggles = Boolean(onSpoke) && !sides.cells && sides.read
  const cell = (key: string, value: number | null, label: string, color: string | null) => {
    const body = (
      <>
        {color ? (
          <span aria-hidden="true" className="inline-block h-3 w-3 shrink-0 self-center rounded-sm" style={{ background: color }} data-swatch={color} />
        ) : null}
        <span className="text-lg font-bold leading-none text-stone-900" data-side-value="">
          {fmt(value)}
        </span>{' '}
        <span className="truncate text-sm leading-tight text-stone-700">{label}</span>
      </>
    )
    if (toggles && (key === 'for' || key === 'against')) {
      const pressed = spoke === key
      return (
        <button
          type="button"
          className={`flex min-w-0 items-baseline gap-1.5 rounded px-1 py-0.5 text-left hover:bg-stone-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-1 ${pressed ? 'bg-stone-100 outline outline-2 outline-stone-500' : ''}`}
          aria-pressed={pressed}
          aria-label={`${fmt(value)} ${label}. ${pressed ? 'Show everyone' : `Show only where people spoke ${key}`}`}
          title={pressed ? 'Show everyone' : `Show only where people spoke ${key}`}
          data-side={key}
          onClick={() => onSpoke!(pressed ? null : (key as SpokeSide))}
        >
          {body}
        </button>
      )
    }
    return (
      <span className="flex min-w-0 items-baseline gap-1.5" data-side={key}>
        {body}
      </span>
    )
  }
  if (sides.noSide && !sides.cells) {
    // #3400: no resident took a side here: one plain line, the counts behind the ⓘ, no row of zeros.
    return (
      <div className="mt-2 border-t border-stone-200 pt-1.5" data-sides-kpi="" data-read="yes" data-no-side="" title={NO_SIDE_LINE}>
        <QuestionLine sides={sides} />
        <p className="m-0 text-sm leading-snug text-stone-700" data-no-side-line="">{NO_SIDE_LINE}</p>
        {sides.basis ? (
          <p className="m-0 mt-1 text-xs text-stone-600" data-sides-info="">
            How this is counted <HowCalculated caption={{ basis: sides.basis }} />
          </p>
        ) : null}
      </div>
    )
  }
  const list = toggles && spoke ? spokeList(spokeQuotes([{ quotes: ctl?.quotes ?? [] }], spoke), spoke, spoke === 'for' ? sides.speakersFor : sides.speakersAgainst) : null
  return (
    <div className="mt-2 border-t border-stone-200 pt-1.5" data-sides-kpi="" data-read={sides.read ? 'yes' : 'no'} title={sides.words}>
      <QuestionLine sides={sides} />
      <p className="m-0 truncate text-sm leading-snug text-stone-700" data-sides-label="" aria-hidden="true">
        {sides.heading ?? (sides.read ? `Residents who took a side in ${sides.place}` : `No meetings read in ${sides.place} yet`)}
      </p>
      {toggles ? null : <span className="sr-only">{sides.words}</span>}
      <div className={`mt-1 grid gap-x-3 ${sides.cells ? 'grid-cols-3' : 'grid-cols-2'}`} aria-hidden={toggles ? undefined : 'true'}>
        {/* No colour without data (AGENTS.md): a place with nothing read gets no swatches. */}
        {sides.cells ? (
          // #3195: the votes or divergence layer's own cells, each with the map's swatch.
          sides.cells.map((c) => <span key={c.key} className="contents">{cell(c.key, c.value, c.label, c.color)}</span>)
        ) : (
          <>
            {/* #3286: people who spoke (the API's public_speakers_*), not meetings; the meeting counts are behind the ⓘ. */}
            {cell('for', sides.speakersFor ?? null, peopleSideLabel(sides.forLabel ?? 'for'), sides.read ? sides.forColor : null)}
            {cell('against', sides.speakersAgainst ?? null, peopleSideLabel(sides.againstLabel ?? 'against'), sides.read ? sides.againstColor : null)}
          </>
        )}
      </div>
      <SidesBar sides={sides} />
      {/* #4566: the base and the unit beside the numbers, not only behind the ⓘ. */}
      {sides.read && !sides.cells && sides.meetingsRead != null ? (
        <p className="m-0 text-xs text-stone-600" data-sides-unit="">
          {`In ${fmt(sides.meetingsRead)} ${sides.meetingsRead === 1 ? 'meeting' : 'meetings'} we read. A person who spoke at two meetings counts twice.`}
        </p>
      ) : null}
      {/* #3566: why people were against and for, for the same place and question. */}
      {sides.cells ? null : <SideReasons view={sides.reasons} />}
      {/* #3481: the meetings for / against / both are in the ⓘ's words (sides.basis), not a second row of numbers. */}
      {sides.basis ? (
        <p className="m-0 mt-1 text-xs text-stone-600" data-sides-info="">
          How this is counted <HowCalculated caption={{ basis: sides.basis }} />
        </p>
      ) : null}
      {list ? (
        <div className="mt-2 border-t border-stone-200 pt-1.5" data-spoke-quotes={spoke}>
          <p className="m-0 text-sm font-semibold leading-snug text-stone-800">{list.heading}</p>
          {list.items.length > 0 ? (
            <ul className="m-0 mt-1 list-none space-y-1.5 p-0">
              {list.items.map((it, i) => (
                <li key={i} className="text-sm leading-snug text-stone-800" data-spoke-quote="">
                  <q className="line-clamp-2" title={it.quote}>{it.quote}</q>
                  <span className="block text-xs text-stone-600">
                    {[it.speaker, it.place].filter(Boolean).join(' · ')}
                    {it.href ? (
                      <>
                        {it.speaker || it.place ? ' · ' : ''}
                        <a className="underline" href={it.href}>{it.linkText}</a>
                      </>
                    ) : null}
                  </span>
                </li>
              ))}
            </ul>
          ) : null}
          <p className="m-0 mt-1 text-xs text-stone-600" data-spoke-count="">{list.line}</p>
        </div>
      ) : null}
    </div>
  )
}
