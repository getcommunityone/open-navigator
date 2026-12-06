import { compareScopeLabel, type CompareChoice } from '../home/readingKey'

interface Props {
  choice: CompareChoice
  /** The proposition the map reads (the API default, or ?proposition=), stated so the scope is never implied. */
  propositionLabel?: string | null
  /** Divergence, but the officials' readings are not validated yet: no area is highlighted, and the label says why. */
  notChecked?: boolean
}

/**
 * Under a topic story's map card (#2016, #2038): the label of what the map is filtered to (the Compare choice) and the
 * proposition read. The label always names the scope the data is read for (CLAUDE.md, scope label rule).
 */
export default function ReadingScope({ choice, propositionLabel, notChecked = false }: Props) {
  return (
    <div className="topic-reading-scope" data-testid="reading-scope">
      <p className="stance-note" data-testid="reading-side-label">
        {compareScopeLabel(choice)}
        {propositionLabel ? <span> · Showing: {propositionLabel}</span> : null}
      </p>
      {notChecked && (
        <p className="stance-note" data-testid="reading-not-checked" role="status">
          The voting officials’ readings have not been checked yet, so no side is shown and nothing is highlighted.
        </p>
      )}
    </div>
  )
}
