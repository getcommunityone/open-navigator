import type { ReactElement } from 'react'
import { giniLetterGradeFromValue } from '../utils/giniLetterGrade'

/** Scorecard & detail panels: large letter + blurb + numeric ACS value. */
export function GiniIncomeCurrentCell(props: { gini: number; numericText: string }): ReactElement {
  const m = giniLetterGradeFromValue(props.gini)
  if (!m) {
    return <span className="tabular-nums text-slate-400">—</span>
  }
  return (
    <div className="flex flex-col items-end gap-0.5">
      <div className="flex items-center justify-end gap-2">
        <span
          className={`text-3xl font-black leading-none tracking-tight ${m.letterClass}`}
          title={`Gini index ${props.gini.toFixed(3)} — letter reflects inequality spread (lower is more equal)`}
        >
          {m.letter}
        </span>
        <span className={`max-w-[6.5rem] text-right text-[10px] font-semibold leading-tight ${m.blurbClass}`}>{m.blurb}</span>
      </div>
      <span className="text-[10px] tabular-nums text-slate-500">{props.numericText}</span>
    </div>
  )
}
