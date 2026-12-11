import { useId } from 'react'
import { ALL_QUESTIONS, mergesByColour } from '../../utils/propositionColor'

interface Props {
  /** The topic's questions (the API's `propositions`), in registry order. */
  propositions: ReadonlyArray<{ slug: string; label: string }>
  /** The question the map shows (the API's `proposition`; `all` for All questions). */
  value: string | null | undefined
  onChange: (slug: string) => void
  /** #3077: offer "All questions" whatever the colour table says (the reads' All questions shows meetings, not sides). */
  withAll?: boolean
}

/** The first option (#2592): every question of the topic, merged by colour. */
export const ALL_QUESTIONS_LABEL = 'All questions'

/**
 * The map card's Question menu (#2080): which of the topic's questions the map is coloured by. Red and teal mean against or
 * for THAT question, and a topic's questions point different ways (against a camping ban is not against shelter beds), so
 * the choice is visible and named. A native select, like the Compare menu. Hidden when the topic has one question.
 * #2592: "All questions" comes first and is the default where every question has a colour direction (local data is spotty
 * per question); its readings are merged by colour, never by for / against.
 */
export default function QuestionMenu({ propositions, value, onChange, withAll: forceAll }: Props) {
  const id = useId()
  if (propositions.length < 2) return null
  const withAll = forceAll ?? mergesByColour(propositions.map((p) => p.slug))
  const options = [...(withAll ? [{ slug: ALL_QUESTIONS, label: ALL_QUESTIONS_LABEL }] : []), ...propositions]
  const current = options.find((p) => p.slug === value) ?? options[0]!
  return (
    <div className="topic-question-menu inline-flex min-w-0 max-w-full items-center gap-x-2 text-xs" data-testid="question-menu">
      <label htmlFor={`${id}-question`} className="font-semibold text-stone-700">
        Question:
      </label>
      <select
        id={`${id}-question`}
        data-testid="question-select"
        // #2133 (owner: "drop down cut off some questions"): as wide as its label, up to the column; only a column too narrow for
        // the label cuts it, with an ellipsis and the whole label as the tooltip.
        className="folio-select min-w-0 max-w-full overflow-hidden text-ellipsis whitespace-nowrap"
        title={sentenceCase(current.label)}
        value={current.slug}
        onChange={(e) => onChange(e.target.value)}
      >
        {options.map((p) => (
          <option key={p.slug} value={p.slug}>
            {sentenceCase(p.label)}
          </option>
        ))}
      </select>
    </div>
  )
}

const sentenceCase = (s: string): string => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s)
