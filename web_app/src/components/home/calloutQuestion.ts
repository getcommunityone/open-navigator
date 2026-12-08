import { ALL_QUESTIONS } from '../../utils/propositionColor'

/**
 * #2592 (owner: "we need the question to show in the sidebar when it is selected"): the map card's line naming the one
 * question its counts are for. Null under All questions (the key says what the colours mean) and on a topic with no question.
 */
export function calloutQuestion(reading: { question?: string | null; proposition?: string | null } | null | undefined): string | null {
  const q = reading?.question?.trim()
  if (!q || reading?.proposition === ALL_QUESTIONS) return null
  return `Question: ${q.charAt(0).toUpperCase()}${q.slice(1)}`
}
