import { useId } from 'react'

interface Props {
  /** The topic's questions (the API's `propositions`), in registry order. */
  propositions: ReadonlyArray<{ slug: string; label: string }>
  /** The question the map shows (the API's `proposition`). */
  value: string | null | undefined
  onChange: (slug: string) => void
}

/**
 * The map card's Question menu (#2080): which of the topic's questions the map is coloured by. Red and teal mean against or
 * for THAT question, and a topic's questions point different ways (against a camping ban is not against shelter beds), so
 * the choice is visible and named. A native select, like the Compare menu. Hidden when the topic has one question.
 */
export default function QuestionMenu({ propositions, value, onChange }: Props) {
  const id = useId()
  if (propositions.length < 2) return null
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
        title={sentenceCase((propositions.find((p) => p.slug === value) ?? propositions[0]!).label)}
        value={value ?? propositions[0]!.slug}
        onChange={(e) => onChange(e.target.value)}
      >
        {propositions.map((p) => (
          <option key={p.slug} value={p.slug}>
            {sentenceCase(p.label)}
          </option>
        ))}
      </select>
    </div>
  )
}

const sentenceCase = (s: string): string => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s)
