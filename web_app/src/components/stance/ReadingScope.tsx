import { TOPIC_SIDES, type TopicSide } from '../../api/topics'
import { sideScopeLabel } from '../home/readingKey'

const WORDS: Record<TopicSide, string> = { public: 'Public', council: 'Council', all: 'All' }

interface Props {
  side: TopicSide
  onSide: (side: TopicSide) => void
  /** The proposition the map reads (the API default, or ?proposition=), stated so the scope is never implied. */
  propositionLabel?: string | null
}

/**
 * Above a topic story's map (#2016): a Public / Council / All choice (a radio group, carried in the URL by the caller),
 * the label of the side shown, and the proposition read. The label always names the side the data is read for.
 */
export default function ReadingScope({ side, onSide, propositionLabel }: Props) {
  return (
    <div className="topic-reading-scope" data-testid="reading-scope">
      <div role="radiogroup" aria-label="Whose position the map shows" className="inline-flex overflow-hidden rounded-md border border-stone-300">
        {TOPIC_SIDES.map((s) => (
          <button
            key={s}
            type="button"
            role="radio"
            aria-checked={side === s}
            data-side={s}
            onClick={() => onSide(s)}
            className={`px-3 py-1 text-sm ${side === s ? 'bg-stone-800 text-white' : 'bg-white text-stone-700 hover:bg-stone-100'}`}
          >
            {WORDS[s]}
          </button>
        ))}
      </div>
      <p className="stance-note" data-testid="reading-side-label">
        {sideScopeLabel(side)}
        {propositionLabel ? <span> · Showing: {propositionLabel}</span> : null}
      </p>
    </div>
  )
}
