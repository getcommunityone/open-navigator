// #2592: what teal and red mean for a topic read as All questions. Every question's readings are merged by colour
// (utils/propositionColor), so the key cannot say "for" or "against" one question; it says what each colour backed across
// them. Plain fixed phrases, written by hand for the topics whose questions all have a direction. Never derived from the
// direction reasons.

import { ALL_QUESTIONS } from './propositionColor'

export interface ColourWords {
  /** The teal swatch's words. */
  teal: string
  /** The red swatch's words. */
  red: string
  /** #2944: the teal count's words on the card's Public and Officials rows ("6 backed limits"). */
  tealShort: string
  /** #2944: the red count's words on the card's rows ("0 backed buying"). */
  redShort: string
}

const HOMELESSNESS: ColourWords = {
  teal: 'Sided with shelter, housing and services',
  red: 'Sided with camping rules or clearing camps',
  tealShort: 'for shelter',
  redShort: 'for camp rules',
}

/** Topic key (the slugs' first part) -> the colour words. */
export const ALL_QUESTIONS_WORDS: Readonly<Record<string, ColourWords>> = {
  'homelessness-and-shelters': HOMELESSNESS,
  'homeless-encampments': HOMELESSNESS,
  // Red also counts meetings that asked for conditions on a project (owner, #2167), so its card word says so (#4568).
  'data-centers': { teal: 'Backed data center projects or sites', red: 'Opposed them or asked for conditions', tealShort: 'backed', redShort: 'opposed or conditions' },
  'license-plate-readers': { teal: 'Backed buying or keeping readers', red: 'Opposed them or asked for limits', tealShort: 'backed', redShort: 'opposed' },
  'short-term-rentals': { teal: 'Backed rules, caps or pauses on rentals', red: 'Backed rental permits', tealShort: 'backed rules', redShort: 'backed permits' },
  'traffic-safety': { teal: 'Backed street safety measures', red: 'Opposed them', tealShort: 'backed', redShort: 'opposed' },
}

/** Neutral words for a topic not in the table (never "for" or "against" a question that isn't selected). */
export const NEUTRAL_COLOUR_WORDS: ColourWords = { teal: 'Green side across the questions', red: 'Red side across the questions', tealShort: 'green side', redShort: 'red side' }

/** The key's words while the map reads All questions; null for one selected question (the key keeps For / Against). */
export function colourWordsFor(
  proposition: string | null | undefined,
  propositions: ReadonlyArray<{ slug: string }> | null | undefined,
): ColourWords | null {
  if (proposition !== ALL_QUESTIONS) return null
  const topic = propositions?.[0]?.slug.split('.')[0]
  return (topic && ALL_QUESTIONS_WORDS[topic]) || NEUTRAL_COLOUR_WORDS
}
