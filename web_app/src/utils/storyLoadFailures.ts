import type { StoryStatus } from './dataStory'
import type { ChartKey } from './stanceGame'

/**
 * One notice for a story's failed loads (#1694). When two or more of a story's datasets fail, the story says so once, at
 * the top, with one "Try again" that retries them all; each failed screen keeps a quiet line instead of its own button.
 * A single failure keeps the screen's own "Try again". A failed part is never shown as empty, and nothing is drawn in
 * place of its numbers.
 */
export const FAILURE_NOTICE_MIN = 2

/** The datasets whose request failed, in the order the story reads them. */
export function failedParts(status: StoryStatus): ChartKey[] {
  return (Object.keys(status) as ChartKey[]).filter((k) => status[k] === 'error')
}

/** True when the failures are many enough for the one notice (and the screens' own buttons step back). */
export function showFailureNotice(failed: readonly unknown[]): boolean {
  return failed.length >= FAILURE_NOTICE_MIN
}

/** The notice's words: how many parts failed, in plain words. Null when the notice isn't shown. */
export function failureNoticeText(failed: readonly unknown[]): string | null {
  if (!showFailureNotice(failed)) return null
  return `${failed.length} parts of this story could not be loaded right now.`
}
