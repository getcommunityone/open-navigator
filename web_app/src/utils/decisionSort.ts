// How a decision list's sort reads to a reader (#4567). Kept out of DecisionCardList.tsx so that file exports only
// its component.
import type { DecisionSort } from '../api/decisions'

/** What "Most disputed" means, shown while that sort is on (#4567). Mirrors `_CONTESTED_WHERE` in
 *  api/routes/decision_browse.py: past two years, a split vote, or with no vote at least two views raised. */
export const DISPUTED_DEFINITION =
  'Disputed = a split vote, or, with no vote on record, at least two differing views raised. Dollar amount = the largest amount named in the item.'

export const NO_DISPUTED_DECISIONS = 'No disputed decisions on record in the past two years.'

/**
 * The sort a list opens on (#4567). An unscoped list opens on Most disputed. A list scoped to a topic, cause,
 * question or meeting opens on Most recent, so it lists every decision its title ("Decisions on …") and its page's
 * counts promise; Most disputed keeps only disputed ones.
 */
export function defaultDecisionSort(scope: {
  topicIds?: number[]
  causeId?: string
  questionId?: string
  meetingId?: number
}): DecisionSort {
  const scoped = Boolean(scope.topicIds?.length || scope.causeId || scope.questionId || scope.meetingId != null)
  return scoped ? 'recent' : 'contested'
}

/** A list title that says what the active sort lists (#4567): Most disputed only lists disputed decisions. */
export function decisionListTitle(sort: DecisionSort, subject: string | null, placeLabel: string): string {
  const place = placeLabel ? ` in ${placeLabel}` : ''
  if (sort === 'contested') {
    return subject
      ? `Disputed decisions on ${subject} in the past two years${place}`
      : `Most disputed decisions in the past two years${place}`
  }
  return subject ? `Decisions on ${subject}${place}` : `Decisions${place}`
}
