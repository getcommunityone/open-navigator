import { useId } from 'react'
import { TOPIC_COMPARES, type TopicCompare, type TopicNeutral } from '../../api/topics'
import { COMPARE_WORDS, type CompareChoice } from '../home/readingKey'

interface Props {
  choice: CompareChoice
  onChange: (next: CompareChoice) => void
}

/**
 * The map card's Compare menu (#2038): a native select (keyboard and screen-reader access for free, and a native picker on
 * a phone) labelled "Compare:", and the "Exclude neutral (no side)" checkbox, enabled in every mode and ticked by default
 * (#2042): ticked, areas with readings but no clear side are drawn in the "came up" grey, not plum. The choice is carried in the URL by the caller (`?compare=`, `&neutral=`).
 */
export default function CompareMenu({ choice, onChange }: Props) {
  const id = useId()
  return (
    <div className="topic-compare-menu inline-flex max-w-full flex-wrap items-center justify-end gap-x-3 gap-y-1 text-xs" data-testid="compare-menu">
      <label htmlFor={`${id}-compare`} className="font-semibold text-stone-700">
        Compare:
      </label>
      <select
        id={`${id}-compare`}
        data-testid="compare-select"
        className="folio-select max-w-full"
        value={choice.compare}
        onChange={(e) => onChange({ ...choice, compare: e.target.value as TopicCompare })}
      >
        {TOPIC_COMPARES.map((c) => (
          <option key={c} value={c}>
            {COMPARE_WORDS[c]}
          </option>
        ))}
      </select>
      <label className="inline-flex items-center gap-1.5 border-l border-stone-300 pl-3 text-stone-800">
        <input
          type="checkbox"
          data-testid="compare-neutral"
          checked={choice.neutral === 'exclude'}
          onChange={(e) => onChange({ ...choice, neutral: (e.target.checked ? 'exclude' : 'include') as TopicNeutral })}
        />
        <span>
          Exclude neutral<span className="compare-neutral-aside"> (no side)</span>
        </span>
      </label>
    </div>
  )
}
