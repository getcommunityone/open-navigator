/** The words a story's Share button and browser tab carry (#1938): the screen's headline plus the site, and a short factual line. */

export const SHARE_SITE = 'Open Navigator'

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
  /** The real facts on screen (the count and basis lines); null/empty when there are none. Never invented. */
  facts?: Array<string | null | undefined>
}

export interface ShareCopy {
  title: string
  text?: string
}

/** The share title (headline or "<Topic> in <place>", then the site) and the text (at most two fact sentences, if any). */
export function composeShareCopy(i: ShareCopyInput): ShareCopy {
  const headline = toPlainText(i.headline)
  const lead = headline || `${i.topic.charAt(0).toUpperCase()}${i.topic.slice(1)} in ${i.placeLabel}`
  const sentences = (i.facts ?? [])
    .map(toPlainText)
    .filter(Boolean)
    .flatMap((f) => f.match(/[^.!?]+[.!?]+(?=\s|$)|[^.!?]+$/g) ?? [])
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 2)
  const title = `${lead.replace(/[.\s]+$/, '')} · ${SHARE_SITE}`
  return sentences.length ? { title, text: sentences.join(' ') } : { title }
}
