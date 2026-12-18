import { useId } from 'react'
import { TOPIC_COMPARES, type TopicCompare, type TopicNeutral } from '../../api/topics'
import { COMPARE_WORDS, type CompareChoice } from '../home/readingKey'

interface Props {
  choice: CompareChoice
  onChange: (next: CompareChoice) => void
  /** #3112: the topic has a survey measure, so the menu offers Survey. Absent: no Survey option. */
  survey?: boolean
  /** #3112: a topic with no for/against readings: only Meetings (today's map) and Survey, and no neutral box. */
  descriptive?: boolean
}

/**
 * The map card's Compare menu (#2038): a native select (keyboard and screen-reader access for free, and a native picker on
 * a phone) labelled "Compare:", and the "Leave no-side places grey" checkbox (#4566), enabled in every mode and ticked by default
 * (#2042): ticked, areas with readings but no clear side are drawn in the "came up" grey, not plum. The choice is carried in the URL by the caller (`?compare=`, `&neutral=`).
 */
export default function CompareMenu({ choice, onChange, survey = false, descriptive = false }: Props) {
  const id = useId()
  const options: readonly TopicCompare[] = descriptive ? ['public', 'survey'] : survey ? [...TOPIC_COMPARES, 'survey'] : TOPIC_COMPARES
  const word = (c: TopicCompare) => (descriptive && c === 'public' ? 'Meetings' : COMPARE_WORDS[c])
  const value = descriptive && choice.compare !== 'survey' ? 'public' : choice.compare
  // The neutral box is about sides: a survey has none, and a descriptive topic has no sides to leave out.
  const showNeutral = !descriptive && choice.compare !== 'survey'
  return (
    <div className="topic-compare-menu inline-flex max-w-full flex-wrap items-center justify-end gap-x-3 gap-y-1 text-xs" data-testid="compare-menu">
      <label htmlFor={`${id}-compare`} className="font-semibold text-stone-700">
        Compare:
      </label>
      <select
        id={`${id}-compare`}
        data-testid="compare-select"
        className="folio-select max-w-full"
        value={value}
        onChange={(e) => onChange({ ...choice, compare: e.target.value as TopicCompare })}
      >
        {options.map((c) => (
          <option key={c} value={c}>
            {word(c)}
          </option>
        ))}
      </select>
      {showNeutral && (
      <label className="inline-flex items-center gap-1.5 border-l border-stone-300 pl-3 text-stone-800">
        <input
          type="checkbox"
          data-testid="compare-neutral"
          checked={choice.neutral === 'exclude'}
          onChange={(e) => onChange({ ...choice, neutral: (e.target.checked ? 'exclude' : 'include') as TopicNeutral })}
        />
        {/* #4566: the label says what ticking does, in plain words (was "Exclude neutral (no side)"). */}
        <span>Leave no-side places grey</span>
      </label>
      )}
    </div>
  )
}
