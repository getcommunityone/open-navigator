import { questionText, choiceLabel, sharePercent, type ZipQuestion } from '../utils/zipLookup'

interface ZipSplitQuestionsProps {
  zip: string
  questions: ZipQuestion[]
  /** layer -> chosen jurisdiction_id */
  answers: Record<string, string>
  onAnswer: (layer: string, jurisdictionId: string) => void
}

// One question per layer the ZIP splits (#2927). Each choice shows its real share of the ZIP's population.
export default function ZipSplitQuestions({ zip, questions, answers, onAnswer }: ZipSplitQuestionsProps) {
  return (
    <div className="space-y-3" data-testid="zip-split-questions">
      {questions.map((q) => (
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
      ))}
    </div>
  )
}
