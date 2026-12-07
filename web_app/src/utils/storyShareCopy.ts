/** The words a story's Share button and browser tab carry (#1938): the screen's headline plus the site, and a short factual line. */

export const SHARE_SITE = 'CommunityOne Navigator'

/** The place exactly as the active scope says it: "National", the state, or "City, State". */
export function sharePlaceLabel(stateName: string | null | undefined, city?: string | null): string {
  if (!stateName) return 'National'
  return city ? `${city}, ${stateName}` : stateName
}

/** Plain text: tags (including `<mark>`) dropped, whitespace collapsed. */
export function toPlainText(s: string | null | undefined): string {
  return (s ?? '')
    .replace(/<[^>]*>/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

export interface ShareCopyInput {
  /** The headline sentence as the page shows it, or null/empty when it has none. */
  headline?: string | null
  /** The topic's plain name, for the fallback: "data centers". */
  topic: string
  /** The active scope's label (sharePlaceLabel). */
  placeLabel: string
  /** The current screen's own heading (a non-Overview screen), used before the page's caption title. */
  screenHeading?: string | null
  /** The current screen's own real facts line(s), used before the caption's basis. */
  screenFacts?: Array<string | null | undefined>
  /** The real facts on screen (the count and basis lines); null/empty when there are none. Never invented. */
  facts?: Array<string | null | undefined>
}

export interface ShareCopy {
  title: string
  text?: string
}

/** The share title (headline or "<Topic> in <place>", then the site) and the text (at most two fact sentences, if any). */
export function composeShareCopy(i: ShareCopyInput): ShareCopy {
  const headline = toPlainText(i.screenHeading) || toPlainText(i.headline)
  const lead = headline || `${i.topic.charAt(0).toUpperCase()}${i.topic.slice(1)} in ${i.placeLabel}`
  const screenFacts = (i.screenFacts ?? []).map(toPlainText).filter(Boolean)
  const sentences = (screenFacts.length ? screenFacts : (i.facts ?? []))
    .map(toPlainText)
    .filter(Boolean)
    .flatMap((f) => f.match(/[^.!?]+[.!?]+(?=\s|$)|[^.!?]+$/g) ?? [])
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 2)
  const title = `${lead.replace(/[.\s]+$/, '')} · ${SHARE_SITE}`
  return sentences.length ? { title, text: sentences.join(' ') } : { title }
}

/** A heading or line that only says the screen is still loading or failed: never shared as the screen's words. */
const NOT_A_FACT = /^loading\b|could not be loaded|^counted from the record\.?$/i

/**
 * What the current screen contributes to the share: its own heading and facts line. The Overview contributes nothing (the
 * page's caption title and basis speak for it); a screen with no usable heading contributes nothing, so the caption stands in.
 * A facts line that is a question, a loading note or not text is left out. Never invents words.
 */
export function screenShareParts(i: { overview: boolean; heading?: unknown; context?: unknown }): {
  screenHeading?: string
  screenFacts?: string[]
} {
  if (i.overview) return {}
  const heading = typeof i.heading === 'string' ? toPlainText(i.heading) : ''
  if (!heading || NOT_A_FACT.test(heading)) return {}
  const ctx = typeof i.context === 'string' ? toPlainText(i.context) : ''
  const usable = ctx && !NOT_A_FACT.test(ctx) && !ctx.endsWith('?')
  return usable ? { screenHeading: heading, screenFacts: [ctx] } : { screenHeading: heading }
}
