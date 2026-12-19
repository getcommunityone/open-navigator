import { useId } from 'react'
import { questionText, choiceLabel, sharePercent, OPTIONAL_LAYERS, type ZipQuestion } from '../utils/zipLookup'

interface ZipSplitQuestionsProps {
  zip: string
  questions: ZipQuestion[]
  /** layer -> chosen jurisdiction_id */
  answers: Record<string, string>
  onAnswer: (layer: string, jurisdictionId: string) => void
  /** Whether the reader ticked "Also choose my school district" (#4674). Off by default. */
  wantSchool?: boolean
  /** Without it, a school district question is never offered. */
  onWantSchool?: (next: boolean) => void
}

// One question per layer the ZIP splits (#2927). Each choice shows its real share of the ZIP's population.
// The school district question is opt-in (owner, #4674): it shows only once the reader ticks the box under the town.
export default function ZipSplitQuestions({
  zip,
  questions,
  answers,
  onAnswer,
  wantSchool = false,
  onWantSchool,
}: ZipSplitQuestionsProps) {
  const boxId = useId()
  const schoolId = useId()
  const always = questions.filter((q) => !OPTIONAL_LAYERS.includes(q.layer))
  const school = onWantSchool ? questions.filter((q) => OPTIONAL_LAYERS.includes(q.layer)) : []
  const renderQuestion = (q: ZipQuestion) => (
    <div key={q.layer} className="rounded-lg border border-amber-200 bg-amber-50 p-4">
      <p className="text-sm font-medium text-amber-900">{questionText(q)}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {q.choices.map((c) => {
          const picked = answers[q.layer] === c.jurisdiction_id
          return (
            <button
              key={c.jurisdiction_id}
              type="button"
              aria-pressed={picked}
              onClick={() => onAnswer(q.layer, c.jurisdiction_id)}
              className={`rounded-full border px-4 py-2 text-sm font-medium text-gray-900 transition-colors hover:border-primary-500 hover:bg-primary-50 ${
                picked ? 'border-primary-500 bg-primary-50' : 'border-gray-300 bg-white'
              }`}
            >
              {choiceLabel(q.layer, c, q.choices)}
              <span className="ml-2 text-xs font-normal text-gray-600">
                {sharePercent(c.population_share)} of ZIP {zip}
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
  return (
    <div className="space-y-3" data-testid="zip-split-questions">
      {always.map(renderQuestion)}
      {school.length > 0 && onWantSchool && (
        <label htmlFor={boxId} className="flex min-h-[44px] cursor-pointer items-center gap-3 text-sm font-medium text-gray-900">
          <input
            id={boxId}
            type="checkbox"
            checked={wantSchool}
            aria-controls={schoolId}
            aria-expanded={wantSchool}
            onChange={(e) => onWantSchool(e.target.checked)}
            className="h-5 w-5 rounded border-gray-400 text-primary-600 focus:ring-primary-500"
          />
          Also choose my school district
        </label>
      )}
      {school.length > 0 && <div id={schoolId}>{wantSchool && school.map(renderQuestion)}</div>}
    </div>
  )
}
