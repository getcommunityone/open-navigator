// Pure helpers for Reels search (#5834): topic toggling and active search choice resolution.
import { SEARCH_MIN, type ReelChoice } from '../../utils/reelChoice'

/** Toggle a topic filter inside Reels search: pressing the active topic clears it (#5834). */
export function toggleSearchTopic(current: string | null, slug: string): string | null {
  return current === slug ? null : slug
}

/**
 * Resolve the active API filter for Reels search (#5834):
 * - If the reader selected a topic pill/row, filter by that topic (stays inside search).
 * - Else if they typed at least SEARCH_MIN characters, search by words (`q`).
 * - Else null (shows the reader's own towns first when they have any, or all clips).
 */
export function activeSearchChoice(asked: string, selectedTopic: string | null): ReelChoice | null {
  if (selectedTopic) return { kind: 'topic', value: selectedTopic }
  return asked.length >= SEARCH_MIN ? { kind: 'q', value: asked } : null
}
